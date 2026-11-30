//! Serialize desktop and agent writes; reject stale UI drafts after agent edits.
use rewire_core::aim::AimSettings;
use rewire_core::profile::Settings;
use rewire_core::tetik_mouse_estimator::TetikSettings;
use rewire_runtime::settings_io;
use serde_json::Value;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

pub(crate) struct SettingsStore {
    path: PathBuf,
    revision: Mutex<u64>,
}

impl SettingsStore {
    pub(crate) fn new(path: PathBuf) -> Self {
        Self { path, revision: Mutex::new(0) }
    }

    pub(crate) fn path(&self) -> &Path { &self.path }

    pub(crate) fn revision(&self) -> u64 {
        *self.revision.lock().unwrap_or_else(|e| e.into_inner())
    }

    pub(crate) fn read(&self) -> Result<(Settings, u64), String> {
        let revision = self.revision.lock().unwrap_or_else(|e| e.into_inner());
        Ok((settings_io::load(&self.path)?, *revision))
    }

    pub(crate) fn save(&self, settings: &Settings, expected_revision: u64) -> Result<(), String> {
        let revision = self.revision.lock().unwrap_or_else(|e| e.into_inner());
        if *revision != expected_revision {
            return Err("Agent changed settings; reload before editing".into());
        }
        settings_io::save(&self.path, settings)
    }

    /// Send an already-saved UI draft only if it is still the current aim.
    pub(crate) fn apply_current_aim(
        &self,
        aim: AimSettings,
        apply: impl FnOnce(AimSettings) -> Result<(), String>,
    ) -> Result<(), String> {
        let _revision = self.revision.lock().unwrap_or_else(|e| e.into_inner());
        let settings = settings_io::load(&self.path)?;
        if settings.active().map(|profile| profile.aim) != Some(aim) {
            return Err("Saved calibration changed; reload before applying".into());
        }
        apply(aim)
    }

    /// Serialize persistence and runtime dispatch against other desktop saves.
    /// The dispatch result remains distinct from successful disk persistence.
    pub(crate) fn patch_aim<T>(
        &self,
        patch: Value,
        dispatch: impl FnOnce(AimSettings) -> T,
    ) -> Result<(AimSettings, u64, T), String> {
        let mut revision = self.revision.lock().unwrap_or_else(|e| e.into_inner());
        let mut settings = settings_io::load(&self.path)?;
        let id = settings.active_profile;
        let profile = settings.profiles.iter_mut().find(|p| p.id == id).ok_or("Missing active profile")?;
        let aim = patched_aim(profile.aim, patch)?;
        profile.aim = aim;
        settings_io::save(&self.path, &settings)?;
        *revision += 1;
        let dispatched = dispatch(aim);
        Ok((aim, *revision, dispatched))
    }
}

fn patched_aim(current: AimSettings, patch: Value) -> Result<AimSettings, String> {
    let mut value = serde_json::to_value(current).map_err(|e| e.to_string())?;
    let fields = patch.as_object().ok_or("Calibration patch must be an object")?;
    if fields.is_empty() { return Err("Calibration patch is empty".into()); }
    let target = value.as_object_mut().ok_or("Invalid calibration")?;
    for (key, next) in fields {
        let previous = target.get_mut(key).ok_or_else(|| format!("Unknown calibration field: {key}"))?;
        if key == "tetik" && next.is_object() {
            if previous.is_null() {
                *previous = serde_json::to_value(TetikSettings::default()).map_err(|e| e.to_string())?;
            }
            let nested = previous.as_object_mut().ok_or("Invalid Tetik settings")?;
            for (field, v) in next.as_object().ok_or("Invalid Tetik patch")? {
                *nested.get_mut(field).ok_or_else(|| format!("Unknown Tetik field: {field}"))? = v.clone();
            }
        } else {
            *previous = next.clone();
        }
    }
    let result: AimSettings = serde_json::from_value(value).map_err(|e| e.to_string())?;
    if !result.valid() { return Err("Invalid calibration values".into()); }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn patch_preserves_unrelated_values_and_rejects_unknown_fields() {
        let base = AimSettings::default();
        let updated = patched_aim(base, json!({"tetik":{"sensitivity":18.0}})).unwrap();
        assert_eq!(updated.full_scale_cps, base.full_scale_cps);
        assert_eq!(updated.tetik.unwrap().sensitivity, 18.0);
        assert_eq!(updated.tetik.unwrap().carry_ms, 40.0);
        assert!(patched_aim(base, json!({"tetik":{"sensitivity":99}})).is_err());
        assert!(patched_aim(base, json!({"unknown":2})).is_err());
        assert!(patched_aim(base, json!({"tetik":{"unknown":2}})).is_err());
    }
}
