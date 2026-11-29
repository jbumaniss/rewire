//! One output session per Windows user. The OS releases the lock on process exit.
use std::fs::{self, File, OpenOptions};
use std::io;
use std::path::PathBuf;

pub(crate) struct SessionLease {
    _file: File,
}

impl SessionLease {
    pub(crate) fn acquire() -> io::Result<Self> {
        let directory = PathBuf::from(
            std::env::var_os("LOCALAPPDATA")
                .ok_or_else(|| io::Error::other("LOCALAPPDATA is missing"))?,
        )
        .join(rewire_core::APP_DIRECTORY);
        fs::create_dir_all(&directory)?;
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(directory.join("session.lock"))?;
        file.try_lock().map_err(|error| {
            io::Error::other(format!(
                "Cannot acquire exclusive VGT session (another mapper may be active): {error}"
            ))
        })?;
        Ok(Self { _file: file })
    }
}
