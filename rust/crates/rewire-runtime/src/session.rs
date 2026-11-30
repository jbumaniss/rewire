//! Windows session: capture worker plus sole owner of virtual controller output.
use crate::aim_update_mailbox::AimUpdateMailbox;
use crate::policy::*;
use crate::scheduler;
pub use crate::snapshot::Snapshot;
use rewire_core::aim::AimSettings;
use rewire_core::engine::Publisher;
use rewire_core::profile::{Profile, Settings};
use rewire_platform_windows::{capture, hidmaestro::XboxOutput};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc;
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

pub struct Session {
    stop: Arc<AtomicBool>,
    control: Arc<capture::ActivationControl>,
    aim_updates: Arc<AimUpdateMailbox>,
    snapshot: Arc<Mutex<Snapshot>>,
    worker: Option<JoinHandle<()>>,
}

impl Session {
    pub fn start(settings: &Settings) -> Result<Self, String> {
        settings.validate().map_err(str::to_owned)?;
        let profile = settings.active().ok_or("No active profile")?.clone();
        let (hotkey, hz) = (settings.hotkey, settings.report_hz);
        let stop = Arc::new(AtomicBool::new(false));
        let control = Arc::new(capture::ActivationControl::default());
        let thread_control = control.clone();
        let aim_updates = Arc::new(AimUpdateMailbox::default());
        let thread_aim_updates = aim_updates.clone();
        let snapshot = Arc::new(Mutex::new(Snapshot {
            phase: "Starting".into(),
            ..Default::default()
        }));
        let thread_stop = stop.clone();
        let thread_snapshot = snapshot.clone();
        let worker = thread::Builder::new()
            .name("vgt-output".into())
            .spawn(move || {
                let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                    run(profile, hotkey, hz, thread_stop, &thread_snapshot, thread_control, &thread_aim_updates)
                }))
                .unwrap_or_else(|_| Err("Runtime worker panicked".into()));
                let mut status = thread_snapshot.lock().unwrap_or_else(|e| e.into_inner());
                let previous = status.clone();
                *status = Snapshot {
                    phase: (if result.is_ok() { "Stopped" } else { "Failed" }).into(),
                    error: result.err(),
                    input_events: previous.input_events,
                    changed_reports: previous.changed_reports,
                    full_deflection_ticks: previous.full_deflection_ticks,
                    diagnostics: previous.diagnostics,
                    worst_input_to_report_ms: previous.worst_input_to_report_ms,
                    keyboard_presses: previous.keyboard_presses,
                    mouse_presses: previous.mouse_presses,
                    last_press: previous.last_press,
                    ..Default::default()
                };
            })
            .map_err(|e| e.to_string())?;
        Ok(Self {
            stop,
            control,
            aim_updates,
            snapshot,
            worker: Some(worker),
        })
    }

    pub fn snapshot(&self) -> Snapshot {
        let mut status = self.snapshot
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .clone();
        if self.stop.load(Ordering::Acquire) && !matches!(status.phase.as_str(), "Stopped" | "Failed") {
            status.phase = "Stopping".into();
        }
        status
    }

    pub fn request_activation(&self, enabled: bool) {
        self.control.request(enabled);
    }

    pub fn request_aim(&self, aim: AimSettings) -> Result<(), String> {
        if self.stop.load(Ordering::Acquire) || self.is_finished() {
            return Err("Mapper is stopping or stopped".into());
        }
        self.aim_updates.request(aim)
    }

    pub fn request_stop(&self) {
        self.stop.store(true, Ordering::Release);
    }

    pub fn is_finished(&self) -> bool {
        self.worker.as_ref().is_none_or(JoinHandle::is_finished)
    }

    pub fn join(&mut self) -> Result<(), String> {
        self.request_stop();
        if let Some(worker) = self.worker.take() {
            join_worker(worker, SESSION_JOIN_TIMEOUT, "Runtime")?;
        }
        match self.snapshot().error {
            Some(error) => Err(error),
            None => Ok(()),
        }
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        let _ = self.join();
    }
}

fn join_worker(worker: JoinHandle<()>, timeout: Duration, name: &str) -> Result<(), String> {
    let deadline = Instant::now() + timeout;
    while !worker.is_finished() {
        if Instant::now() >= deadline {
            // Dropping the handle detaches; it does not kill a native thread.
            return Err(format!("{name} worker shutdown timed out"));
        }
        thread::sleep(JOIN_POLL);
    }
    worker.join().map_err(|_| format!("{name} worker panicked"))
}

struct CaptureGuard {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}
impl Drop for CaptureGuard {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(thread) = self.thread.take() {
            let _ = join_worker(thread, CAPTURE_JOIN_TIMEOUT, "Capture");
        }
    }
}

fn run(
    profile: Profile,
    hotkey: u16,
    hz: u16,
    stop: Arc<AtomicBool>,
    shared: &Mutex<Snapshot>,
    control: Arc<capture::ActivationControl>,
    aim_updates: &AimUpdateMailbox,
) -> Result<(), String> {
    let output = XboxOutput::connect().map_err(|e| e.to_string())?;
    let lease = output.capture_lease();
    // Keep the request alive across capture and report scheduling, including
    // orderly worker shutdown. A rejected request is nonfatal.
    let timer_resolution =
        rewire_platform_windows::timer_resolution_guard::TimerResolutionGuard::request();
    let mut publisher = Publisher::new(output);
    let (sender, receiver) = mpsc::sync_channel(INPUT_QUEUE_CAPACITY);
    let (ready_tx, ready_rx) = mpsc::sync_channel(1);
    let failed = Arc::new(AtomicBool::new(false));
    let capture_stop = stop.clone();
    let capture_failed = failed.clone();
    let capture_profile = profile.clone();
    let worker = thread::Builder::new()
        .name("vgt-input".into())
        .spawn(move || {
            let _lease = lease;
            capture::run(
                &capture_profile,
                hotkey,
                sender,
                capture_stop,
                capture_failed,
                ready_tx,
                control,
            );
        })
        .map_err(|e| e.to_string())?;
    let mut guard = CaptureGuard {
        stop: stop.clone(),
        thread: Some(worker),
    };
    let result = (|| {
        ready_rx
            .recv_timeout(CAPTURE_START_TIMEOUT)
            .map_err(|e| e.to_string())??;
        scheduler::Schedule {
            receiver,
            ready_rx: &ready_rx,
            stop: &stop,
            failed: &failed,
            capture_worker: guard.thread.as_ref().ok_or("Capture worker missing")?,
            shared,
            aim_updates,
            fine_timer_acquired: timer_resolution.acquired(),
        }
        .run(profile, hz, &mut publisher)?;

        Ok(())
    })();
    // Neutralize before releasing input hooks, even when the loop failed.
    stop.store(true, Ordering::Release);
    let neutral = publisher.neutralize().map_err(|e| e.to_string());
    let joined = guard.thread.take().map_or(Ok(()), |worker| {
        join_worker(worker, CAPTURE_JOIN_TIMEOUT, "Capture")
    });
    drop(guard);
    let close = publisher.into_inner().close().map_err(|e| e.to_string());
    let capture_result = if failed.load(Ordering::Acquire) {
        Err(ready_rx
            .try_recv()
            .ok()
            .and_then(Result::err)
            .unwrap_or_else(|| "Input capture failed during session".into()))
    } else {
        Ok(())
    };
    result
        .and(neutral)
        .and(joined)
        .and(capture_result)
        .and(close)
}
