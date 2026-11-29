//! Window identity and cursor confinement; no mappings or hook state.
use rewire_core::activation::WindowIdentity;
use std::io;
use std::ptr::null;
use windows_sys::Win32::Foundation::{HWND, RECT};
use windows_sys::Win32::UI::Input::KeyboardAndMouse::GetAsyncKeyState;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    ClipCursor, GetForegroundWindow, GetWindowRect, GetWindowTextW, GetWindowThreadProcessId,
};

pub(super) fn foreground() -> Option<WindowIdentity> {
    // SAFETY: Win32 fills a local DWORD; HWND is used only as opaque identity.
    unsafe {
        let hwnd = GetForegroundWindow();
        let mut pid = 0;
        if hwnd.is_null() || GetWindowThreadProcessId(hwnd, &mut pid) == 0 || pid == 0 {
            return None;
        }
        Some(WindowIdentity {
            handle: hwnd as usize,
            process_id: pid,
        })
    }
}

pub(super) fn describe(target: WindowIdentity) -> String {
    let mut buffer = [0u16; 256];
    // SAFETY: bounded local buffer; GetWindowTextW reads the foreign window caption.
    let length = unsafe { GetWindowTextW(target.handle as HWND, buffer.as_mut_ptr(), buffer.len() as i32) };
    let title = String::from_utf16_lossy(&buffer[..length.max(0) as usize]);
    if title.is_empty() {
        format!("Window 0x{:X} (PID {})", target.handle, target.process_id)
    } else {
        format!("{title} (PID {})", target.process_id)
    }
}

pub(super) fn pressed(code: u16) -> bool {
    // SAFETY: valid virtual-key integer; only the documented high bit is used.
    unsafe { GetAsyncKeyState(i32::from(code)) < 0 }
}

pub(super) fn valid_identity(target: WindowIdentity) -> bool {
    let mut pid = 0;
    // SAFETY: local DWORD and opaque HWND; verify owning process.
    unsafe {
        GetWindowThreadProcessId(target.handle as HWND, &mut pid) != 0 && pid == target.process_id
    }
}

#[derive(Default)]
pub(super) struct CursorLock {
    clipped: bool,
}

impl Drop for CursorLock {
    fn drop(&mut self) {
        if self.clipped {
            // SAFETY: release only confinement acquired by this object.
            unsafe {
                ClipCursor(null());
            }
        }
    }
}

impl CursorLock {
    pub(super) fn update(&mut self, target: Option<WindowIdentity>) -> io::Result<()> {
        // SAFETY: clip rectangle is stack-local; release only a clip acquired here.
        unsafe {
            if let Some(target) = target {
                let mut rect = RECT::default();
                if GetWindowRect(target.handle as HWND, &mut rect) == 0 {
                    return Err(io::Error::last_os_error());
                }
                if rect.right <= rect.left || rect.bottom <= rect.top {
                    return Err(io::Error::other("Invalid target window rectangle"));
                }
                // Keep the cursor stationary within the bound window. No cursor hiding.
                let x = rect.left + (rect.right - rect.left) / 2;
                let y = rect.top + (rect.bottom - rect.top) / 2;
                let point = RECT {
                    left: x,
                    top: y,
                    right: x + 1,
                    bottom: y + 1,
                };
                if ClipCursor(&point) == 0 {
                    return Err(io::Error::last_os_error());
                }
                self.clipped = true;
            } else if self.clipped {
                if ClipCursor(null()) == 0 {
                    return Err(io::Error::last_os_error());
                }
                self.clipped = false;
            }
        }
        Ok(())
    }
}
