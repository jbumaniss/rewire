//! Cursor confinement independent of application focus.
use std::io;
use std::ptr::null;
use windows_sys::Win32::Foundation::{POINT, RECT};
use windows_sys::Win32::UI::WindowsAndMessaging::{ClipCursor, GetCursorPos};

#[derive(Default)]
pub(super) struct CursorLock {
    point: Option<RECT>,
}

impl CursorLock {
    pub(super) fn update(&mut self, active: bool) -> io::Result<()> {
        if !active {
            return self.release();
        }
        let point = match self.point {
            Some(point) => point,
            None => {
                let mut cursor = POINT::default();
                // SAFETY: Win32 writes to a local POINT.
                if unsafe { GetCursorPos(&mut cursor) } == 0 {
                    return Err(io::Error::last_os_error());
                }
                RECT {
                    left: cursor.x,
                    top: cursor.y,
                    right: cursor.x.saturating_add(1),
                    bottom: cursor.y.saturating_add(1),
                }
            }
        };
        // SAFETY: the rectangle is valid for the duration of the call.
        if unsafe { ClipCursor(&point) } == 0 {
            return Err(io::Error::last_os_error());
        }
        self.point = Some(point);
        Ok(())
    }

    fn release(&mut self) -> io::Result<()> {
        if self.point.is_some() {
            // SAFETY: release confinement acquired by this object.
            if unsafe { ClipCursor(null()) } == 0 {
                return Err(io::Error::last_os_error());
            }
            self.point = None;
        }
        Ok(())
    }
}

impl Drop for CursorLock {
    fn drop(&mut self) {
        let _ = self.release();
    }
}
