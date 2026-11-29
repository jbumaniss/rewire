//! Win32 Raw Input and low-level button hooks on one message-pump thread.
//! All callback state is thread-local. No driver calls or blocking queue sends.
use rewire_core::activation::{Activation, ActivationState, WindowIdentity};
use rewire_core::mapping::Input;
use rewire_core::engine::InputEvent;
use rewire_core::ownership::{Edge, Ownership};
use rewire_core::profile::Profile;
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::io;
use std::mem::size_of;
use std::ptr::{null, null_mut};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::SyncSender;
use std::time::Instant;
use windows_sys::Win32::Foundation::{HWND, LPARAM, LRESULT, RECT, WPARAM};
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::UI::Input::KeyboardAndMouse::GetAsyncKeyState;
use windows_sys::Win32::UI::Input::{
    GetRawInputData, RAWINPUT, RAWINPUTDEVICE, RAWINPUTHEADER, RID_INPUT, RIDEV_INPUTSINK,
    RIDEV_REMOVE, RIM_TYPEMOUSE, RegisterRawInputDevices,
};
use windows_sys::Win32::UI::WindowsAndMessaging::*;

#[derive(Debug, Clone, Copy)]
pub struct TimedEvent {
    pub at: Instant,
    pub event: InputEvent,
}

struct Context {
    activation: Activation,
    state: ActivationState,
    hotkey: u16,
    previous_hotkey: bool,
    ownership: Ownership,
    mapped: BTreeSet<Input>,
    sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>,
    failed: Arc<AtomicBool>,
}

thread_local! {
    static CONTEXT: RefCell<Option<Context>> = const { RefCell::new(None) };
}

fn foreground() -> Option<WindowIdentity> {
    // SAFETY: Win32 fills a local DWORD; HWND is used only as opaque identity.
    unsafe {
        let hwnd = GetForegroundWindow();
        let mut pid = 0;
        if hwnd.is_null() || GetWindowThreadProcessId(hwnd, &mut pid) == 0 || pid == 0 {
            return None;
        }
        Some(WindowIdentity { handle: hwnd as usize, process_id: pid })
    }
}

fn pressed(code: u16) -> bool {
    // SAFETY: valid virtual-key integer; only the documented high bit is used.
    unsafe { GetAsyncKeyState(i32::from(code)) < 0 }
}

impl Context {
    fn emit(&mut self, event: InputEvent) -> bool {
        if self.sender.try_send(TimedEvent { at: Instant::now(), event }).is_err() {
            self.failed.store(true, Ordering::Release);
            self.activation.disarm();
            self.state = ActivationState::Disarmed;
            return false;
        }
        true
    }

    fn refresh(&mut self, poll_hotkey: bool) {
        if self.failed.load(Ordering::Acquire) || self.stopping.load(Ordering::Acquire) {
            self.activation.disarm();
        } else if poll_hotkey {
            self.previous_hotkey = pressed(self.hotkey);
        }
        if let Some(target) = self.activation.target() {
            // SAFETY: only query the opaque HWND; verify its process identity too.
            let mut pid = 0;
            let valid = unsafe {
                GetWindowThreadProcessId(target.handle as HWND, &mut pid) != 0
                    && pid == target.process_id
            };
            if !valid { self.activation.invalidate(target); }
        }
        let next = if self.failed.load(Ordering::Acquire) || self.stopping.load(Ordering::Acquire) {
            ActivationState::Disarmed
        } else {
            self.activation.update(self.previous_hotkey, foreground())
        };
        if next != self.state {
            self.state = next;
            self.emit(InputEvent::Activation(next));
        }
    }

    fn button(&mut self, input: Input, down: bool, passthrough: bool) -> bool {
        self.refresh(false);
        let capture = !passthrough && self.state == ActivationState::Active
            && self.mapped.contains(&input);
        match self.ownership.edge(input, down, capture) {
            Edge::Pass => false,
            Edge::Suppress => true,
            Edge::Press => {
                if self.emit(InputEvent::Button(input, true)) { true }
                else {
                    // The press was not accepted by the runtime. Pass its pair.
                    self.ownership.edge(input, false, false);
                    self.ownership.edge(input, true, false);
                    false
                }
            }
            Edge::Release => {
                if self.state == ActivationState::Active {
                    self.emit(InputEvent::Button(input, false));
                }
                true
            }
        }
    }
}

fn with_context<T>(f: impl FnOnce(&mut Context) -> T) -> Option<T> {
    CONTEXT.with(|cell| {
        let mut ctx = cell.try_borrow_mut().ok()?;
        ctx.as_mut().map(f)
    })
}

unsafe extern "system" fn keyboard_hook(code: i32, w: WPARAM, l: LPARAM) -> LRESULT {
    if code == 0 && l != 0 {
        // SAFETY: Win32 supplies a KBDLLHOOKSTRUCT for HC_ACTION.
        let event = unsafe { &*(l as *const KBDLLHOOKSTRUCT) };
        let down = w as u32 == WM_KEYDOWN || w as u32 == WM_SYSKEYDOWN;
        let up = w as u32 == WM_KEYUP || w as u32 == WM_SYSKEYUP;
        if (down || up) && event.flags & LLKHF_INJECTED == 0 {
            let swallow = with_context(|ctx| {
                if event.vkCode == u32::from(ctx.hotkey) { return false; }
                ctx.button(Input::Key(event.vkCode as u16), down, event.flags & LLKHF_ALTDOWN != 0)
            }).unwrap_or(false);
            if swallow { return 1; }
        }
    }
    // SAFETY: forward original hook arguments untouched.
    unsafe { CallNextHookEx(null_mut(), code, w, l) }
}

unsafe extern "system" fn mouse_hook(code: i32, w: WPARAM, l: LPARAM) -> LRESULT {
    if code == 0 && l != 0 {
        // SAFETY: Win32 supplies a MSLLHOOKSTRUCT for HC_ACTION.
        let event = unsafe { &*(l as *const MSLLHOOKSTRUCT) };
        let button = match w as u32 {
            WM_LBUTTONDOWN => Some((1, true)), WM_LBUTTONUP => Some((1, false)),
            WM_RBUTTONDOWN => Some((2, true)), WM_RBUTTONUP => Some((2, false)),
            WM_MBUTTONDOWN => Some((3, true)), WM_MBUTTONUP => Some((3, false)),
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

fn raw_motion(l: LPARAM) -> io::Result<()> {
    // SAFETY: RAWINPUT is correctly aligned; size matches this architecture.
    // Only mouse reports are registered and only initialized mouse data is read.
    unsafe {
        let mut raw = RAWINPUT::default();
        let mut size = size_of::<RAWINPUT>() as u32;
        let count = GetRawInputData(l as _, RID_INPUT, (&mut raw as *mut RAWINPUT).cast(),
            &mut size, size_of::<RAWINPUTHEADER>() as u32);
        if count == u32::MAX { return Err(io::Error::last_os_error()); }
        if raw.header.dwType != RIM_TYPEMOUSE || count < (size_of::<RAWINPUTHEADER>() + 24) as u32 {
            return Ok(());
        }
        let mouse = raw.data.mouse;
        if mouse.usFlags & 1 == 0 && (mouse.lLastX != 0 || mouse.lLastY != 0) {
            with_context(|ctx| {
                ctx.refresh(false);
                if ctx.state == ActivationState::Active {
                    ctx.emit(InputEvent::Motion(mouse.lLastX, mouse.lLastY));
                }
            });
        }
    }
    Ok(())
}

struct Resources {
    window: HWND,
    keyboard: HHOOK,
    mouse: HHOOK,
    raw: bool,
    clipped: bool,
}

impl Drop for Resources {
    fn drop(&mut self) {
        // SAFETY: resources were acquired by this same thread; null means absent.
        unsafe {
            if self.clipped { ClipCursor(null()); }
            if !self.mouse.is_null() { UnhookWindowsHookEx(self.mouse); }
            if !self.keyboard.is_null() { UnhookWindowsHookEx(self.keyboard); }
            if self.raw {
                let device = RAWINPUTDEVICE {
                    usUsagePage: 1, usUsage: 2, dwFlags: RIDEV_REMOVE, hwndTarget: null_mut(),
                };
                RegisterRawInputDevices(&device, 1, size_of::<RAWINPUTDEVICE>() as u32);
            }
            if !self.window.is_null() { DestroyWindow(self.window); }
        }
        CONTEXT.with(|ctx| *ctx.borrow_mut() = None);
    }
}

impl Resources {
    fn update_clip(&mut self, target: Option<WindowIdentity>) -> io::Result<()> {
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
                let point = RECT { left: x, top: y, right: x + 1, bottom: y + 1 };
                if ClipCursor(&point) == 0 { return Err(io::Error::last_os_error()); }
                self.clipped = true;
            } else if self.clipped {
                if ClipCursor(null()) == 0 { return Err(io::Error::last_os_error()); }
                self.clipped = false;
            }
        }
        Ok(())
    }
}

/// Blocks on the capture worker. Startup result is sent once; errors thereafter
/// set failed. The owner must neutralize on failure and join the worker.
pub fn run(
    profile: &Profile, hotkey: u16, sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>, failed: Arc<AtomicBool>,
    ready: SyncSender<Result<(), String>>,
) {
    let result = run_inner(profile, hotkey, sender, stopping, failed.clone(), &ready);
    if let Err(error) = result {
        let _ = ready.try_send(Err(error.to_string()));
        failed.store(true, Ordering::Release);
    }
}

fn run_inner(
    profile: &Profile, hotkey: u16, sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>, failed: Arc<AtomicBool>,
    ready: &SyncSender<Result<(), String>>,
) -> io::Result<()> {
    let mut resources = Resources { window: null_mut(), keyboard: null_mut(), mouse: null_mut(), raw: false, clipped: false };
    let mapped: BTreeSet<_> = profile.bindings.iter().map(|b| b.input).collect();
    let mut ownership = Ownership::default();
    for input in &mapped {
        let code = match input {
            Input::Key(code) => *code,
            Input::Mouse(n) => match n { 1 => 1, 2 => 2, 3 => 4, 4 => 5, 5 => 6, _ => 0 },
        };
        if pressed(code) { ownership.edge(*input, true, false); }
    }
    let mut activation = Activation::new(std::process::id());
    let initial_hotkey = pressed(hotkey);
    activation.update(initial_hotkey, None);
    CONTEXT.with(|cell| {
        *cell.borrow_mut() = Some(Context {
            activation, state: ActivationState::Disarmed, hotkey, previous_hotkey: initial_hotkey,
            ownership, mapped, sender, stopping: stopping.clone(), failed: failed.clone(),
        });
    });
    // SAFETY: system STATIC class, invisible message-only HWND, valid callback pointers.
    // Hooks are installed on the same thread that owns CONTEXT and the message pump.
    unsafe {
        let instance = GetModuleHandleW(null());
        let class = [83u16, 84, 65, 84, 73, 67, 0]; // STATIC
        resources.window = CreateWindowExW(0, class.as_ptr(), null(), 0, 0, 0, 0, 0,
            HWND_MESSAGE, null_mut(), instance, null());
        if resources.window.is_null() { return Err(io::Error::last_os_error()); }
        let device = RAWINPUTDEVICE {
            usUsagePage: 1, usUsage: 2, dwFlags: RIDEV_INPUTSINK, hwndTarget: resources.window,
        };
        if RegisterRawInputDevices(&device, 1, size_of::<RAWINPUTDEVICE>() as u32) == 0 {
            return Err(io::Error::last_os_error());
        }
        resources.raw = true;
        resources.keyboard = SetWindowsHookExW(WH_KEYBOARD_LL, Some(keyboard_hook), instance, 0);
        if resources.keyboard.is_null() { return Err(io::Error::last_os_error()); }
        resources.mouse = SetWindowsHookExW(WH_MOUSE_LL, Some(mouse_hook), instance, 0);
        if resources.mouse.is_null() { return Err(io::Error::last_os_error()); }
    }
    ready.send(Ok(())).map_err(|_| io::Error::other("Runtime stopped during startup"))?;
    let mut previous_target = None;
    let mut next_clip_refresh = Instant::now();
    loop {
        if stopping.load(Ordering::Acquire) || failed.load(Ordering::Acquire) { break; }
        let target = with_context(|ctx| {
            ctx.refresh(true);
            if ctx.state == ActivationState::Active { ctx.activation.target() } else { None }
        }).flatten();
        let now = Instant::now();
        if target != previous_target || (target.is_some() && now >= next_clip_refresh) {
            resources.update_clip(target)?;
            previous_target = target;
            next_clip_refresh = now + std::time::Duration::from_millis(100);
        }
        // SAFETY: MSG is initialized by PeekMessage; WM_INPUT is read before DefWindowProc.
        // Limit each batch so focus/stop checks cannot starve under heavy mouse input.
        unsafe {
            let mut message = MSG::default();
            for _ in 0..128 {
                if PeekMessageW(&mut message, null_mut(), 0, 0, PM_REMOVE) == 0 { break; }
                if message.message == WM_QUIT { return Err(io::Error::other("Capture message loop closed")); }
                if message.message == WM_INPUT {
                    let result = raw_motion(message.lParam);
                    DefWindowProcW(message.hwnd, message.message, message.wParam, message.lParam);
                    result?;
                } else {
                    TranslateMessage(&message);
                    DispatchMessageW(&message);
                }
            }
            // Wait for actual Windows messages, polling activation at most every requested 2 ms.
            if MsgWaitForMultipleObjectsEx(0, null(), 2, QS_ALLINPUT, MWMO_INPUTAVAILABLE) == u32::MAX {
                return Err(io::Error::last_os_error());
            }
        }
    }
    resources.update_clip(None)?;
    Ok(())
}
