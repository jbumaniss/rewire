//! Cursor confinement and restoration independent of application focus.
use super::monitor_edge_selector::parking_point;
use std::io;
use std::ptr::null;
use windows_sys::Win32::Foundation::{POINT, RECT};
use windows_sys::Win32::UI::WindowsAndMessaging::{ClipCursor, GetCursorPos, SetCursorPos};

struct CursorPosition {
    original: POINT,
    parked: RECT,
}

#[derive(Default)]
pub(super) struct CursorLock {
    position: Option<CursorPosition>,
}

impl CursorLock {
    pub(super) fn update(&mut self, active: bool) -> io::Result<()> {
        if !active {
            return self.release();
        }
        if let Some(position) = &self.position {
            // Refresh existing confinement without generating a new mouse warp.
            return confine(&position.parked);
        }
        let original = cursor_position()?;
        let point = parking_point(original)?;
        let parked = RECT {
            left: point.x,
            top: point.y,
            right: point.x + 1,
            bottom: point.y + 1,
        };
        confine(&parked)?;
        // Record ownership before the next fallible operation, for rollback.
        self.position = Some(CursorPosition { original, parked });
        if let Err(error) = move_cursor(point) {
            let _ = self.release();
            return Err(error);
        }
        Ok(())
    }

    fn release(&mut self) -> io::Result<()> {
        if self.position.is_none() {
            return Ok(());
        }
        // SAFETY: release confinement acquired by this object.
        if unsafe { ClipCursor(null()) } == 0 {
            return Err(io::Error::last_os_error());
        }
        if let Some(position) = self.position.take() {
            move_cursor(position.original)?;
        }
        Ok(())
    }
}

impl Drop for CursorLock {
    fn drop(&mut self) {
        let _ = self.release();
    }
}

fn cursor_position() -> io::Result<POINT> {
    let mut point = POINT::default();
    // SAFETY: Win32 writes to a local POINT.
    if unsafe { GetCursorPos(&mut point) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(point)
}

fn confine(rect: &RECT) -> io::Result<()> {
    // SAFETY: rectangle is valid for the duration of the call.
    if unsafe { ClipCursor(rect) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

fn move_cursor(point: POINT) -> io::Result<()> {
    // SAFETY: SetCursorPos takes screen coordinates by value.
    if unsafe { SetCursorPos(point.x, point.y) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}
