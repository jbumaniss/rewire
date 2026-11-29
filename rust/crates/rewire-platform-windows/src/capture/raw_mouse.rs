//! Decode a relative Raw Input mouse packet through the official Windows ABI.
use super::context::with_context;
use std::io;
use std::mem::size_of;
use windows_sys::Win32::Foundation::LPARAM;
use windows_sys::Win32::UI::Input::{
    GetRawInputData, RAWINPUT, RAWINPUTHEADER, RAWMOUSE, RID_INPUT, RIM_TYPEMOUSE,
};

const MOUSE_MOVE_ABSOLUTE_FLAG: u16 = 0x0001;

pub(super) fn raw_motion(l: LPARAM) -> io::Result<()> {
    // SAFETY: RAWINPUT is correctly aligned; size matches this architecture.
    // Only mouse reports are registered and only initialized mouse data is read.
    unsafe {
        let mut raw = RAWINPUT::default();
        let mut size = size_of::<RAWINPUT>() as u32;
        let count = GetRawInputData(
            l as _,
            RID_INPUT,
            (&mut raw as *mut RAWINPUT).cast(),
            &mut size,
            size_of::<RAWINPUTHEADER>() as u32,
        );
        if count == u32::MAX {
            return Err(io::Error::last_os_error());
        }
        if raw.header.dwType != RIM_TYPEMOUSE
            || count < (size_of::<RAWINPUTHEADER>() + size_of::<RAWMOUSE>()) as u32
        {
            return Ok(());
        }
        let mouse = raw.data.mouse;
        if mouse.usFlags & MOUSE_MOVE_ABSOLUTE_FLAG == 0 && (mouse.lLastX != 0 || mouse.lLastY != 0)
        {
            with_context(|ctx| ctx.motion(mouse.lLastX, mouse.lLastY));
        }
    }
    Ok(())
}
