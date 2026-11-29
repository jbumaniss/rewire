//! Named persistent mappings. No executable names or game-specific behavior.
use crate::aim::AimSettings;
use crate::mapping::{Binding, Control, Input};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

pub const SCHEMA_VERSION: u32 = 1;
pub const DEFAULT_HOTKEY: u16 = 0x79; // F10

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Profile {
    pub id: u32,
    pub name: String,
    pub bindings: Vec<Binding>,
    pub aim: AimSettings,
}

impl Profile {
    pub fn generic() -> Self {
        use Control::*;
        let keys = [
            (0x57, LeftUp),
            (0x53, LeftDown),
            (0x41, LeftLeft),
            (0x44, LeftRight),
            (0x20, Button(crate::controller::Button::South)),
            (0x45, Button(crate::controller::Button::East)),
            (0x52, Button(crate::controller::Button::West)),
            (0x46, Button(crate::controller::Button::North)),
            (0x51, Button(crate::controller::Button::LeftShoulder)),
            (0x47, Button(crate::controller::Button::RightShoulder)),
            (0xA0, Button(crate::controller::Button::LeftStick)),
            (0x43, Button(crate::controller::Button::RightStick)),
            (0x1B, Button(crate::controller::Button::Menu)),
            (0x09, Button(crate::controller::Button::View)),
            (0x26, Button(crate::controller::Button::DpadUp)),
            (0x28, Button(crate::controller::Button::DpadDown)),
            (0x25, Button(crate::controller::Button::DpadLeft)),
            (0x27, Button(crate::controller::Button::DpadRight)),
        ];
        let mut bindings: Vec<_> = keys
            .into_iter()
            .map(|(code, control)| Binding {
                input: Input::Key(code),
                control,
            })
            .collect();
        bindings.extend([
            Binding {
                input: Input::Mouse(1),
                control: RightTrigger,
            },
            Binding {
                input: Input::Mouse(2),
                control: LeftTrigger,
            },
            Binding {
                input: Input::Key(0x58),
                control: RightTrigger,
            },
            Binding {
                input: Input::Key(0x5A),
                control: LeftTrigger,
            },
        ]);
        Self {
            id: 1,
            name: "Default".into(),
            bindings,
            aim: AimSettings::default(),
        }
    }

    pub fn captures(&self, input: Input) -> bool {
        self.bindings.iter().any(|binding| binding.input == input)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Settings {
    pub version: u32,
    pub active_profile: u32,
    pub hotkey: u16,
    pub report_hz: u16,
    pub profiles: Vec<Profile>,
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            version: SCHEMA_VERSION,
            active_profile: 1,
            hotkey: DEFAULT_HOTKEY,
            report_hz: 250,
            profiles: vec![Profile::generic()],
        }
    }
}

impl Settings {
    pub fn validate(&self) -> Result<(), &'static str> {
        if self.version != SCHEMA_VERSION {
            return Err("Unsupported settings version");
        }
        if !(0x70..=0x87).contains(&self.hotkey) {
            return Err("Choose a function key for activation");
        }
        if !(125..=1000).contains(&self.report_hz) {
            return Err("Invalid report frequency");
        }
        if self.profiles.is_empty() || self.profiles.len() > 100 {
            return Err("Invalid profile count");
        }
        let mut ids = BTreeSet::new();
        for p in &self.profiles {
            if p.id == 0
                || !ids.insert(p.id)
                || p.name.trim().is_empty()
                || p.name.chars().count() > 100
                || !p.aim.valid()
                || p.bindings.len() > 512
            {
                return Err("Invalid profile");
            }
            for b in &p.bindings {
                match b.input {
                    Input::Key(code)
                        if (8..=254).contains(&code)
                            && code != self.hotkey
                            && ![0x10, 0x11, 0x12, 0xA4, 0xA5, 0x5B, 0x5C].contains(&code) => {}
                    Input::Mouse(code) if (1..=5).contains(&code) => {}
                    _ => return Err("Invalid or reserved input"),
                }
            }
        }
        self.active().ok_or("Invalid active profile")?;
        Ok(())
    }
    /// Mutate the profile collection only after validating the resulting draft.
    pub fn copy_active_profile(&mut self, blank: bool) -> Result<(), &'static str> {
        self.validate()?;
        let id = self
            .profiles
            .iter()
            .map(|p| p.id)
            .max()
            .unwrap_or_default()
            .checked_add(1)
            .ok_or("Profile IDs exhausted")?;
        let mut profile = if blank {
            Profile::generic()
        } else {
            self.active().ok_or("No active profile")?.clone()
        };
        profile.id = id;
        if blank {
            profile.name = "New profile".into();
            profile.bindings.clear();
        } else {
            profile.name = format!("{} copy", profile.name.chars().take(95).collect::<String>());
        }
        let mut draft = self.clone();
        draft.profiles.push(profile);
        draft.active_profile = id;
        draft.validate()?;
        *self = draft;
        Ok(())
    }

    pub fn remove_active_profile(&mut self) -> Result<(), &'static str> {
        self.validate()?;
        if self.profiles.len() == 1 {
            return Err("Keep at least one profile");
        }
        let mut draft = self.clone();
        draft.profiles.retain(|p| p.id != self.active_profile);
        draft.active_profile = draft.profiles[0].id;
        draft.validate()?;
        *self = draft;
        Ok(())
    }

    pub fn active(&self) -> Option<&Profile> {
        self.profiles.iter().find(|p| p.id == self.active_profile)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn profile_operations_preserve_valid_state() {
        let mut settings = Settings::default();
        assert!(settings.remove_active_profile().is_err());
        settings.copy_active_profile(false).unwrap();
        assert_eq!(settings.active_profile, 2);
        assert_eq!(settings.profiles[0].bindings, settings.profiles[1].bindings);
        settings.copy_active_profile(true).unwrap();
        assert!(settings.active().unwrap().bindings.is_empty());
        settings.remove_active_profile().unwrap();
        assert_eq!(settings.active_profile, 1);
        assert_eq!(settings.profiles.len(), 2);
        assert!(settings.validate().is_ok());
    }
    #[test]
    fn generic_settings_are_valid() {
        assert!(Settings::default().validate().is_ok());
    }
    #[test]
    fn rejects_unknown_active_profile_and_reserved_input() {
        let mut settings = Settings {
            active_profile: 99,
            ..Default::default()
        };
        assert!(settings.validate().is_err());
        settings.active_profile = 1;
        settings.profiles[0].bindings.push(Binding {
            input: Input::Key(settings.hotkey),
            control: Control::LeftUp,
        });
        assert!(settings.validate().is_err());
    }
    #[test]
    fn profiles_have_independent_settings() {
        let mut settings = Settings::default();
        let mut other = settings.profiles[0].clone();
        other.id = 2;
        other.name = "Second".into();
        other.aim.horizontal = 2.0;
        settings.profiles.push(other);
        settings.active_profile = 2;
        assert!(settings.validate().is_ok());
        assert_eq!(settings.active().unwrap().aim.horizontal, 2.0);
        assert_eq!(settings.profiles[0].aim.horizontal, 1.0);
    }
}
