//! Physical key state at capture startup.
use windows_sys::Win32::UI::Input::KeyboardAndMouse::GetAsyncKeyState;

pub(super) fn pressed(code: u16) -> bool {
    // SAFETY: valid virtual-key integer; only the documented high bit is used.
    unsafe { GetAsyncKeyState(i32::from(code)) < 0 }
}
