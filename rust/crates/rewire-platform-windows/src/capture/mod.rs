//! Native capture composition and message loop.
mod activation_control;
mod context;
mod cursor_guard_process;
mod cursor_lock;
mod system_cursor_visibility;
mod hooks;
mod keyboard_state;
mod monitor_edge_selector;
mod raw_mouse;
mod resources;

pub use activation_control::ActivationControl;
pub use cursor_guard_process::{CURSOR_GUARD_ARGUMENT, restore_cursor_theme, run_cursor_guard};
use context::with_context;
use raw_mouse::raw_motion;
use resources::Resources;
use rewire_core::engine::InputEvent;
use rewire_core::profile::Profile;
use std::io;
use std::ptr::{null, null_mut};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::SyncSender;
use std::time::{Duration, Instant};
use cursor_guard_process::CursorGuardProcess;
use cursor_lock::CursorLock;
use windows_sys::Win32::UI::WindowsAndMessaging::*;

// Initial policies, not measured guarantees. Keep them out of domain code.
const ACTIVATION_POLL_MS: u32 = 2;
const MESSAGE_BATCH_LIMIT: usize = 128;
const CLIP_REFRESH: Duration = Duration::from_millis(100);

#[derive(Debug, Clone, Copy)]
pub struct TimedEvent {
    pub at: Instant,
    pub event: InputEvent,
}

/// Blocks on the capture worker. Startup result is sent once; errors thereafter
/// set failed. The owner must neutralize on failure and join the worker.
pub fn run(
    profile: &Profile,
    hotkey: u16,
    sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>,
    failed: Arc<AtomicBool>,
    ready: SyncSender<Result<(), String>>,
    control: Arc<ActivationControl>,
) {
    let result = run_inner(profile, hotkey, sender, stopping, failed.clone(), &ready, control);
    if let Err(error) = result {
        let _ = ready.try_send(Err(error.to_string()));
        failed.store(true, Ordering::Release);
    }
}

fn run_inner(
    profile: &Profile,
    hotkey: u16,
    sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>,
    failed: Arc<AtomicBool>,
    ready: &SyncSender<Result<(), String>>,
    control: Arc<ActivationControl>,
) -> io::Result<()> {
    let mut visibility = CursorGuardProcess::start()?;
    let mut resources = Resources::new();
    context::install(profile, hotkey, sender, stopping.clone(), failed.clone(), control);
    resources.register()?;
    let mut cursor = CursorLock::default();
    ready
        .send(Ok(()))
        .map_err(|_| io::Error::other("Runtime stopped during startup"))?;
    let mut previous_active = false;
    let mut next_clip_refresh = Instant::now();
    loop {
        if stopping.load(Ordering::Acquire) || failed.load(Ordering::Acquire) {
            break;
        }
        let active = with_context(|ctx| {
            ctx.refresh();
            ctx.active()
        })
        .unwrap_or(false);
        let now = Instant::now();
        if active != previous_active || (active && now >= next_clip_refresh) {
            cursor.update(active)?;
            visibility.set_hidden(active)?;
            previous_active = active;
            next_clip_refresh = now + CLIP_REFRESH;
        }
        // SAFETY: MSG is initialized by PeekMessage; WM_INPUT is read before DefWindowProc.
        // Limit each batch so activation/stop checks cannot starve under heavy mouse input.
        unsafe {
            let mut message = MSG::default();
            for _ in 0..MESSAGE_BATCH_LIMIT {
                if PeekMessageW(&mut message, null_mut(), 0, 0, PM_REMOVE) == 0 {
                    break;
                }
                if message.message == WM_QUIT {
                    return Err(io::Error::other("Capture message loop closed"));
                }
                if message.message == WM_INPUT {
                    let result = raw_motion(message.lParam);
                    DefWindowProcW(
                        message.hwnd,
                        message.message,
                        message.wParam,
                        message.lParam,
                    );
                    result?;
                } else {
                    TranslateMessage(&message);
                    DispatchMessageW(&message);
                }
            }
            // Wait for actual Windows messages, polling activation at most every requested 2 ms.
            if MsgWaitForMultipleObjectsEx(
                0,
                null(),
                ACTIVATION_POLL_MS,
                QS_ALLINPUT,
                MWMO_INPUTAVAILABLE,
            ) == u32::MAX
            {
                return Err(io::Error::last_os_error());
            }
        }
    }
    cursor.update(false)?;
    visibility.set_hidden(false)?;
    Ok(())
}
