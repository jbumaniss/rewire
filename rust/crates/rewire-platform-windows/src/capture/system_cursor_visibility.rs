//! Temporary system cursor replacement. Never writes the user's cursor scheme.
use std::io;
use std::ptr::null_mut;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateCursor, GetSystemMetrics, SetSystemCursor, SystemParametersInfoW, SM_CXCURSOR,
    SM_CYCURSOR, SPI_SETCURSORS,
};

// Standard system cursor IDs documented by SetSystemCursor.
const CURSOR_IDS: [u32; 13] = [
    32512, 32513, 32514, 32515, 32516, 32642, 32643, 32644, 32645, 32646, 32648, 32649,
    32650,
];

#[derive(Default)]
pub(super) struct SystemCursorVisibility {
    dirty: bool,
}

impl SystemCursorVisibility {
    pub(super) fn set_hidden(&mut self, hidden: bool) -> io::Result<()> {
        if hidden == self.dirty {
            return Ok(());
        }
        if hidden {
            // Mark before the first mutation, so partial failure is recoverable.
            self.dirty = true;
            if let Err(error) = hide_system_cursors() {
                let _ = self.set_hidden(false);
                return Err(error);
            }
        } else {
            restore_system_cursors()?;
            self.dirty = false;
        }
        Ok(())
    }
}

impl Drop for SystemCursorVisibility {
    fn drop(&mut self) {
        let _ = self.set_hidden(false);
    }
}

fn hide_system_cursors() -> io::Result<()> {
    // SAFETY: these metrics take no pointers.
    let (width, height) = unsafe {
        (GetSystemMetrics(SM_CXCURSOR), GetSystemMetrics(SM_CYCURSOR))
    };
    if !(1..=1024).contains(&width) || !(1..=1024).contains(&height) {
        return Err(io::Error::other("Invalid system cursor dimensions"));
    }
    // A monochrome cursor is transparent where AND=1 and XOR=0.
    // Scanlines are word aligned.
    let bytes = (width as usize).div_ceil(16) * 2 * height as usize;
    let and_mask = vec![0xffu8; bytes];
    let xor_mask = vec![0u8; bytes];
    for id in CURSOR_IDS {
        // SAFETY: both mask buffers are valid for the specified dimensions.
        // SetSystemCursor takes ownership of each separately created handle.
        unsafe {
            let cursor = CreateCursor(
                null_mut(), 0, 0, width, height, and_mask.as_ptr().cast(), xor_mask.as_ptr().cast(),
            );
            if cursor.is_null() {
                return Err(io::Error::last_os_error());
            }
            if SetSystemCursor(cursor, id) == 0 {
                return Err(io::Error::last_os_error());
            }
        }
    }
    Ok(())
}

pub(super) fn restore_system_cursors() -> io::Result<()> {
    // SAFETY: SPI_SETCURSORS reloads the current cursor theme; no pointer or
    // profile-write flag is required.
    if unsafe { SystemParametersInfoW(SPI_SETCURSORS, 0, null_mut(), 0) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}
