//! Versioned JSON settings. No migration guesses or destructive recovery.
use rewire_core::profile::Settings;
use std::fs;
use std::io::{self, Write};
use std::time::{SystemTime, UNIX_EPOCH};
use std::path::{Path, PathBuf};
use tempfile::NamedTempFile;

pub fn default_path() -> io::Result<PathBuf> {
    let root = std::env::var_os("LOCALAPPDATA")
        .ok_or_else(|| io::Error::other("LOCALAPPDATA is missing; supply a config path"))?;
    Ok(PathBuf::from(root)
        .join(rewire_core::APP_DIRECTORY)
        .join("profiles.json"))
}

pub fn load(path: &Path) -> Result<Settings, String> {
    let file = match fs::File::open(path) {
        Ok(file) => file,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(Settings::default()),
        Err(error) => return Err(error.to_string()),
    };
    let settings: Settings = serde_json::from_reader(file).map_err(|error| error.to_string())?;
    settings.validate().map_err(str::to_owned)?;
    Ok(settings)
}

pub fn save(path: &Path, settings: &Settings) -> Result<(), String> {
    settings.validate().map_err(str::to_owned)?;
    let mut bytes = serde_json::to_vec_pretty(settings).map_err(|e| e.to_string())?;
    bytes.push(b'\n');
    write_atomic(path, &bytes)
}

/// Write complete files using the same atomic persistence policy as settings.
pub fn write_atomic(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    let mut file = NamedTempFile::new_in(parent).map_err(|error| error.to_string())?;
    file.write_all(bytes).map_err(|error| error.to_string())?;
    file.as_file()
        .sync_all()
        .map_err(|error| error.to_string())?;
    file.persist(path).map_err(|error| error.to_string())?;
    Ok(())
}

/// Validate imported content before it can replace any settings.
pub fn parse_import(json: &str) -> Result<Settings, String> {
    if json.len() > 4 * 1024 * 1024 {
        return Err("Settings import exceeds 4 MiB".into());
    }
    let settings: Settings = serde_json::from_str(json.trim_start_matches('\u{feff}'))
        .map_err(|e| e.to_string())?;
    settings.validate().map_err(str::to_owned)?;
    Ok(settings)
}

/// Export the complete configuration into the current user's exports directory.
pub fn export(path: &Path, settings: &Settings) -> Result<PathBuf, String> {
    settings.validate().map_err(str::to_owned)?;
    let directory = path.parent().ok_or("Missing settings directory")?.join("exports");
    fs::create_dir_all(&directory).map_err(|e| e.to_string())?;
    let stamp = SystemTime::now().duration_since(UNIX_EPOCH).map_err(|e| e.to_string())?.as_millis();
    let mut bytes = serde_json::to_vec_pretty(settings).map_err(|e| e.to_string())?;
    bytes.push(b'\n');
    // A unique named export never overwrites a previous backup.
    let mut file = tempfile::Builder::new()
        .prefix(&format!("profiles-{stamp}-"))
        .suffix(".json")
        .tempfile_in(directory)
        .map_err(|e| e.to_string())?;
    file.write_all(&bytes).map_err(|e| e.to_string())?;
    file.as_file().sync_all().map_err(|e| e.to_string())?;
    let (_, path) = file.keep().map_err(|e| e.to_string())?;
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn round_trip_preserves_independent_profiles() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("profiles.json");
        let mut settings = load(&path).unwrap();
        assert!(!path.exists());
        let mut profile = settings.profiles[0].clone();
        profile.id = 2;
        profile.name = "Another game".into();
        profile.aim.horizontal = 2.0;
        settings.profiles.push(profile);
        settings.active_profile = 2;
        save(&path, &settings).unwrap();
        assert_eq!(load(&path).unwrap(), settings);
    }
    #[test]
    fn exports_are_unique_and_import_is_validated() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("profiles.json");
        let settings = Settings::default();
        let first = export(&path, &settings).unwrap();
        let second = export(&path, &settings).unwrap();
        assert_ne!(first, second);
        assert!(!path.exists());
        assert_eq!(parse_import(&fs::read_to_string(first).unwrap()).unwrap(), settings);
        assert!(parse_import("{\"version\":99}").is_err());
        assert!(parse_import("{broken").is_err());
    }

    #[test]
    fn invalid_file_and_invalid_save_are_non_destructive() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("profiles.json");
        fs::write(&path, b"{broken").unwrap();
        assert!(load(&path).is_err());
        let settings = Settings {
            version: 99,
            ..Default::default()
        };
        assert!(save(&path, &settings).is_err());
        assert_eq!(fs::read(&path).unwrap(), b"{broken");
    }
}
