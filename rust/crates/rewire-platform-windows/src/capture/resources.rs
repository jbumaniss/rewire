//! RAII ownership of the Win32 message window and registrations.
use super::context;
use super::hooks::{keyboard_hook, mouse_hook};
use std::io;
use std::mem::size_of;
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::HWND;
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::Input::{
    RAWINPUTDEVICE, RIDEV_INPUTSINK, RIDEV_REMOVE, RegisterRawInputDevices,
};
use windows_sys::Win32::UI::WindowsAndMessaging::*;

const GENERIC_DESKTOP_PAGE: u16 = 1;
const MOUSE_USAGE: u16 = 2;

pub(super) struct Resources {
    window: HWND,
    keyboard: HHOOK,
    mouse: HHOOK,
    raw: bool,
}

impl Drop for Resources {
    fn drop(&mut self) {
        // SAFETY: resources were acquired by this same thread; null means absent.
        unsafe {
            if !self.mouse.is_null() {
                UnhookWindowsHookEx(self.mouse);
            }
            if !self.keyboard.is_null() {
                UnhookWindowsHookEx(self.keyboard);
            }
            if self.raw {
                let device = RAWINPUTDEVICE {
                    usUsagePage: GENERIC_DESKTOP_PAGE,
                    usUsage: MOUSE_USAGE,
                    dwFlags: RIDEV_REMOVE,
                    hwndTarget: null_mut(),
                };
                RegisterRawInputDevices(&device, 1, size_of::<RAWINPUTDEVICE>() as u32);
            }
            if !self.window.is_null() {
                DestroyWindow(self.window);
            }
        }
        context::clear();
    }
}

impl Resources {
    pub(super) fn new() -> Self {
        Self {
            window: null_mut(),
            keyboard: null_mut(),
            mouse: null_mut(),
            raw: false,
        }
    }
    pub(super) fn register(&mut self) -> io::Result<()> {
        // SAFETY: system STATIC class, invisible message-only HWND, valid callback pointers.
        // Hooks are installed on the same thread that owns CONTEXT and the message pump.
        unsafe {
            let instance = GetModuleHandleW(null());
            if instance.is_null() {
                return Err(io::Error::last_os_error());
            }
            let class: Vec<u16> = "STATIC\0".encode_utf16().collect();
            self.window = CreateWindowExW(
                0,
                class.as_ptr(),
                null(),
                0,
                0,
                0,
                0,
                0,
                HWND_MESSAGE,
                null_mut(),
                instance,
                null(),
            );
            if self.window.is_null() {
                return Err(io::Error::last_os_error());
            }
            let device = RAWINPUTDEVICE {
                usUsagePage: GENERIC_DESKTOP_PAGE,
                usUsage: MOUSE_USAGE,
                dwFlags: RIDEV_INPUTSINK,
                hwndTarget: self.window,
            };
            if RegisterRawInputDevices(&device, 1, size_of::<RAWINPUTDEVICE>() as u32) == 0 {
                return Err(io::Error::last_os_error());
            }
            self.raw = true;
            self.keyboard = SetWindowsHookExW(WH_KEYBOARD_LL, Some(keyboard_hook), instance, 0);
            if self.keyboard.is_null() {
                return Err(io::Error::last_os_error());
            }
            self.mouse = SetWindowsHookExW(WH_MOUSE_LL, Some(mouse_hook), instance, 0);
            if self.mouse.is_null() {
                return Err(io::Error::last_os_error());
            }
        }
        Ok(())
    }
}
