//! Versioned JSON settings. No migration guesses or destructive recovery.
use rewire_core::profile::Settings;
use std::fs;
use std::io::{self, Write};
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
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    let mut file = NamedTempFile::new_in(parent).map_err(|error| error.to_string())?;
    serde_json::to_writer_pretty(&mut file, settings).map_err(|error| error.to_string())?;
    file.write_all(b"\n").map_err(|error| error.to_string())?;
    file.as_file()
        .sync_all()
        .map_err(|error| error.to_string())?;
    file.persist(path).map_err(|error| error.to_string())?;
    Ok(())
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
