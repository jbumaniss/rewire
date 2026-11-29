//! Windows session: capture worker plus sole owner of virtual controller output.
use rewire_core::activation::ActivationState;
use rewire_core::controller::{Button, ControllerReport};
use rewire_core::engine::{Engine, InputEvent, Publisher};
use rewire_core::profile::{Profile, Settings};
use rewire_platform_windows::{capture, hidmaestro::XboxOutput};
use serde::Serialize;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

#[derive(Debug, Clone, Serialize)]
pub struct Snapshot {
    pub phase: &'static str,
    pub error: Option<String>,
    pub buttons: Vec<Button>,
    pub left: [f32; 2],
    pub right: [f32; 2],
    pub triggers: [f32; 2],
    pub input_events: u64,
    pub changed_reports: u64,
    pub worst_input_to_report_ms: f64,
}

impl Default for Snapshot {
    fn default() -> Self {
        Self { phase: "Stopped", error: None, buttons: Vec::new(), left: [0.0; 2],
            right: [0.0; 2], triggers: [0.0; 2], input_events: 0,
            changed_reports: 0, worst_input_to_report_ms: 0.0 }
    }
}

impl Snapshot {
    fn report(&mut self, state: ActivationState, report: ControllerReport) {
        self.phase = match state {
            ActivationState::Disarmed => "Disarmed",
            ActivationState::ArmedAway => "Armed away",
            ActivationState::Active => "Active",
        };
        self.buttons = Button::ALL.into_iter().filter(|b| report.buttons.contains(*b)).collect();
        self.left = [report.left.x(), report.left.y()];
        self.right = [report.right.x(), report.right.y()];
        self.triggers = [report.left_trigger.value(), report.right_trigger.value()];
    }
}

pub struct Session {
    stop: Arc<AtomicBool>,
    snapshot: Arc<Mutex<Snapshot>>,
    worker: Option<JoinHandle<()>>,
}

impl Session {
    pub fn start(settings: &Settings) -> Result<Self, String> {
        settings.validate().map_err(str::to_owned)?;
        let profile = settings.active().ok_or("No active profile")?.clone();
        let (hotkey, hz) = (settings.hotkey, settings.report_hz);
        let stop = Arc::new(AtomicBool::new(false));
        let snapshot = Arc::new(Mutex::new(Snapshot { phase: "Starting", ..Default::default() }));
        let thread_stop = stop.clone();
        let thread_snapshot = snapshot.clone();
        let worker = thread::Builder::new().name("rewire-output".into()).spawn(move || {
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                run(profile, hotkey, hz, thread_stop, &thread_snapshot)
            })).unwrap_or_else(|_| Err("Runtime worker panicked".into()));
            let mut status = thread_snapshot.lock().unwrap_or_else(|e| e.into_inner());
            let totals = (status.input_events, status.changed_reports, status.worst_input_to_report_ms);
            *status = Snapshot { phase: if result.is_ok() { "Stopped" } else { "Failed" },
                error: result.err(), input_events: totals.0, changed_reports: totals.1,
                worst_input_to_report_ms: totals.2, ..Default::default() };
        }).map_err(|e| e.to_string())?;
        Ok(Self { stop, snapshot, worker: Some(worker) })
    }

    pub fn snapshot(&self) -> Snapshot {
        self.snapshot.lock().unwrap_or_else(|e| e.into_inner()).clone()
    }

    pub fn request_stop(&self) { self.stop.store(true, Ordering::Release); }

    pub fn is_finished(&self) -> bool {
        self.worker.as_ref().is_none_or(JoinHandle::is_finished)
    }

    pub fn join(&mut self) -> Result<(), String> {
        self.request_stop();
        if let Some(worker) = self.worker.take() {
            worker.join().map_err(|_| "Runtime worker panicked".to_string())?;
        }
        match self.snapshot().error { Some(error) => Err(error), None => Ok(()) }
    }
}

impl Drop for Session {
    fn drop(&mut self) {
        let _ = self.join();
    }
}

struct CaptureGuard {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}
impl Drop for CaptureGuard {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(thread) = self.thread.take() { let _ = thread.join(); }
    }
}

fn run(profile: Profile, hotkey: u16, hz: u16, stop: Arc<AtomicBool>,
       shared: &Mutex<Snapshot>) -> Result<(), String> {
    let mut publisher = Publisher::new(XboxOutput::connect().map_err(|e| e.to_string())?);
    let (sender, receiver) = mpsc::sync_channel(4096);
    let (ready_tx, ready_rx) = mpsc::sync_channel(1);
    let failed = Arc::new(AtomicBool::new(false));
    let capture_stop = stop.clone();
    let capture_failed = failed.clone();
    let capture_profile = profile.clone();
    let worker = thread::Builder::new().name("rewire-input".into()).spawn(move || {
        capture::run(&capture_profile, hotkey, sender, capture_stop, capture_failed, ready_tx);
    }).map_err(|e| e.to_string())?;
    let guard = CaptureGuard { stop: stop.clone(), thread: Some(worker) };
    let result = (|| {
        ready_rx.recv_timeout(Duration::from_secs(5)).map_err(|e| e.to_string())??;
        let mut engine = Engine::new(profile);
        let mut stats = Snapshot::default();
        stats.report(engine.state(), engine.report());
        *shared.lock().unwrap_or_else(|e| e.into_inner()) = stats.clone();
        let interval = Duration::from_secs_f64(1.0 / f64::from(hz));
        let mut last_tick = Instant::now();
        let mut next_tick = last_tick + interval;
        let mut next_snapshot = last_tick + Duration::from_millis(50);
        let mut pending_motion: Option<Instant> = None;
        while !stop.load(Ordering::Acquire) {
            if failed.load(Ordering::Acquire) {
                return Err(ready_rx.try_recv().ok().and_then(Result::err)
                    .unwrap_or_else(|| "Input capture failed or queue overflowed".into()));
            }
            if guard.thread.as_ref().is_some_and(JoinHandle::is_finished) {
                return Err("Input capture stopped unexpectedly".into());
            }
            let now = Instant::now();
            let timeout = next_tick.saturating_duration_since(now).min(Duration::from_millis(5));
            match receiver.recv_timeout(timeout) {
                Ok(message) => {
                    if stop.load(Ordering::Acquire) { break; }
                    if failed.load(Ordering::Acquire) {
                        return Err("Input capture failed or queue overflowed".into());
                    }
                    if message.at.elapsed() > Duration::from_millis(100) {
                        return Err("Input backlog exceeded 100 ms; disarmed".into());
                    }
                    stats.input_events += 1;
                    match message.event {
                        InputEvent::Motion(..) => {
                            pending_motion.get_or_insert(message.at);
                        }
                        InputEvent::Activation(_) => { pending_motion = None; }
                        _ => {}
                    }
                    if let Some(report) = engine.handle(message.event)
                        && publisher.publish(report).map_err(|e| e.to_string())?
                    {
                        stats.changed_reports += 1;
                        stats.worst_input_to_report_ms = stats.worst_input_to_report_ms
                            .max(message.at.elapsed().as_secs_f64() * 1000.0);
                    }
                }
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => return Err("Input capture disconnected".into()),
            }
            let now = Instant::now();
            if now >= next_tick {
                let elapsed = now.duration_since(last_tick).as_secs_f32();
                last_tick = now;
                next_tick = now + interval;
                if publisher.publish(engine.tick(elapsed)).map_err(|e| e.to_string())? {
                    stats.changed_reports += 1;
                    if let Some(at) = pending_motion {
                        stats.worst_input_to_report_ms = stats.worst_input_to_report_ms
                            .max(at.elapsed().as_secs_f64() * 1000.0);
                    }
                }
                pending_motion = None;
            }
            if now >= next_snapshot {
                stats.report(engine.state(), engine.report());
                *shared.lock().unwrap_or_else(|e| e.into_inner()) = stats.clone();
                next_snapshot = now + Duration::from_millis(50);
            }
        }
        Ok(())
    })();
    // Neutralize before releasing input hooks, even when the loop failed.
    stop.store(true, Ordering::Release);
    let neutral = publisher.neutralize().map_err(|e| e.to_string());
    drop(guard);
    let close = publisher.into_inner().close().map_err(|e| e.to_string());
    let capture_result = if failed.load(Ordering::Acquire) {
        Err(ready_rx.try_recv().ok().and_then(Result::err)
            .unwrap_or_else(|| "Input capture failed during session".into()))
    } else {
        Ok(())
    };
    result.and(neutral).and(capture_result).and(close)
}
