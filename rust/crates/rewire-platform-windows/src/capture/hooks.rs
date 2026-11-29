//! Minimal native callbacks; send ordered edges without waiting for output.
use super::context::with_context;
use rewire_core::mapping::Input;
use std::ptr::null_mut;
use windows_sys::Win32::Foundation::{LPARAM, LRESULT, WPARAM};
use windows_sys::Win32::UI::WindowsAndMessaging::*;

pub(super) unsafe extern "system" fn keyboard_hook(code: i32, w: WPARAM, l: LPARAM) -> LRESULT {
    if code == 0 && l != 0 {
        // SAFETY: Win32 supplies a KBDLLHOOKSTRUCT for HC_ACTION.
        let event = unsafe { &*(l as *const KBDLLHOOKSTRUCT) };
        let down = w as u32 == WM_KEYDOWN || w as u32 == WM_SYSKEYDOWN;
        let up = w as u32 == WM_KEYUP || w as u32 == WM_SYSKEYUP;
        if (down || up) && event.flags & LLKHF_INJECTED == 0 {
            let swallow = with_context(|ctx| {
                if event.vkCode == u32::from(ctx.hotkey()) {
                    // Global low-level hook: handle actual edges, not sampled key state.
                    // Keep Alt+F-key combinations available to Windows.
                    if event.flags & LLKHF_ALTDOWN == 0 || up {
                        ctx.hotkey_event(down);
                    }
                    return false;
                }
                ctx.button(
                    Input::Key(event.vkCode as u16),
                    down,
                    event.flags & LLKHF_ALTDOWN != 0,
                )
            })
            .unwrap_or(false);
            if swallow {
                return 1;
            }
        }
    }
    // SAFETY: forward original hook arguments untouched.
    unsafe { CallNextHookEx(null_mut(), code, w, l) }
}

pub(super) unsafe extern "system" fn mouse_hook(code: i32, w: WPARAM, l: LPARAM) -> LRESULT {
    if code == 0 && l != 0 {
        // SAFETY: Win32 supplies a MSLLHOOKSTRUCT for HC_ACTION.
        let event = unsafe { &*(l as *const MSLLHOOKSTRUCT) };
        let button = match w as u32 {
            WM_LBUTTONDOWN => Some((1, true)),
            WM_LBUTTONUP => Some((1, false)),
            WM_RBUTTONDOWN => Some((2, true)),
            WM_RBUTTONUP => Some((2, false)),
            WM_MBUTTONDOWN => Some((3, true)),
            WM_MBUTTONUP => Some((3, false)),
            WM_XBUTTONDOWN | WM_XBUTTONUP => match event.mouseData >> 16 {
                1 => Some((4, w as u32 == WM_XBUTTONDOWN)),
                2 => Some((5, w as u32 == WM_XBUTTONDOWN)),
                _ => None,
            },
            _ => None,
        };
        if event.flags & LLMHF_INJECTED == 0
            && let Some((button, down)) = button
            && with_context(|ctx| ctx.button(Input::Mouse(button), down, false)).unwrap_or(false)
        {
            return 1;
        }
    }
    // SAFETY: forward original hook arguments untouched.
    unsafe { CallNextHookEx(null_mut(), code, w, l) }
}
