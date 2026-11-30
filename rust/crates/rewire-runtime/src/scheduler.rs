//! Report scheduling independent of the specific output adapter.
use crate::aim_update_mailbox::AimUpdateMailbox;
use crate::diagnostic_trace_writer::{DiagnosticTraceWriter, TraceRecord, micros};
use crate::policy::*;
use crate::snapshot::Snapshot;
use rewire_core::activation_service::ActivationState;
use rewire_core::controller::ControllerOutput;
use rewire_core::engine::{Engine, InputEvent, Publisher};
use rewire_core::profile::Profile;
use rewire_core::mapping::Input;
use rewire_platform_windows::capture::TimedEvent;
use std::fmt::Display;
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

pub(crate) struct Schedule<'a> {
    pub receiver: Receiver<TimedEvent>,
    pub ready_rx: &'a Receiver<Result<(), String>>,
    pub stop: &'a AtomicBool,
    pub failed: &'a AtomicBool,
    pub capture_worker: &'a JoinHandle<()>,
    pub shared: &'a Mutex<Snapshot>,
    pub aim_updates: &'a AimUpdateMailbox,
    pub fine_timer_acquired: bool,
}

impl Schedule<'_> {
    pub(crate) fn run<T: ControllerOutput>(
        self,
        profile: Profile,
        hz: u16,
        publisher: &mut Publisher<T>,
    ) -> Result<(), String>
    where
        T::Error: Display,
    {
        let Self {
            receiver,
            ready_rx,
            stop,
            failed,
            capture_worker,
            shared,
            aim_updates,
            fine_timer_acquired,
        } = self;
        let mut stats = Snapshot { applied_aim: Some(profile.aim), ..Snapshot::default() };
        stats.diagnostics.target_hz = hz;
        stats.diagnostics.fine_timer_acquired = fine_timer_acquired;
        let trace = DiagnosticTraceWriter::start().ok();
        stats.diagnostics.trace_available = trace.is_some();
        log_trace(&trace, &mut stats, TraceRecord::Start { report_hz: hz, aim: profile.aim });
        let mut engine = Engine::new(profile);
        stats.report(engine.state(), engine.report());
        *shared.lock().unwrap_or_else(|e| e.into_inner()) = stats.clone();
        let interval = Duration::from_secs_f64(1.0 / f64::from(hz));
        let origin = Instant::now();
        let mut next_tick = origin + interval;
        let mut next_snapshot = origin + SNAPSHOT_INTERVAL;
        let mut pending_motion: Option<Instant> = None;
        let mut last_motion: Option<Instant> = None;
        let mut last_active_tick: Option<Instant> = None;
        while !stop.load(Ordering::Acquire) {
            if failed.load(Ordering::Acquire) {
                return Err(ready_rx
                    .try_recv()
                    .ok()
                    .and_then(Result::err)
                    .unwrap_or_else(|| "Input capture failed or queue overflowed".into()));
            }
            if capture_worker.is_finished() {
                return Err("Input capture stopped unexpectedly".into());
            }
            let now = Instant::now();
            let timeout = next_tick
                .saturating_duration_since(now)
                .min(MAX_RECEIVE_WAIT);
            let mut immediate_snapshot = false;
            match receiver.recv_timeout(timeout) {
                Ok(message) => {
                    if stop.load(Ordering::Acquire) {
                        break;
                    }
                    if failed.load(Ordering::Acquire) {
                        return Err("Input capture failed or queue overflowed".into());
                    }
                    if message.at.elapsed() > INPUT_AGE_LIMIT {
                        return Err(format!(
                            "Input backlog exceeded {:?}; disarmed",
                            INPUT_AGE_LIMIT
                        ));
                    }
                    stats.input_events += 1;
                    stats.diagnostics.input_queue.record(message.at.elapsed());
                    match message.event {
                        InputEvent::Motion(dx, dy) => {
                            pending_motion.get_or_insert(message.at);
                            log_trace(&trace, &mut stats, TraceRecord::Motion { at_us: micros(message.at.saturating_duration_since(origin)), dx, dy, queue_us: micros(message.at.elapsed()) });
                            stats.diagnostics.motion_packets += 1;
                            stats.diagnostics.mouse_distance_counts += f64::from(dx).hypot(f64::from(dy));
                            if let Some(previous) = last_motion.replace(message.at) {
                                // Idle gaps are not mouse polling intervals.
                                let gap = message.at.saturating_duration_since(previous);
                                if gap <= Duration::from_millis(100) {
                                    stats.diagnostics.motion_packet_gap.record(gap);
                                }
                            }
                        }
                        InputEvent::Activation(state) => {
                            log_trace(&trace, &mut stats, TraceRecord::Activation { at_us: micros(message.at.saturating_duration_since(origin)), active: state == ActivationState::Active });
                            pending_motion = None;
                            last_motion = None;
                            last_active_tick = None;
                            immediate_snapshot = true;
                        }
                        InputEvent::Button(input, down) => {
                            immediate_snapshot = true;
                            if down {
                                match input {
                                    Input::Key(_) => stats.keyboard_presses += 1,
                                    Input::Mouse(_) => stats.mouse_presses += 1,
                                }
                                stats.last_press = Some(input);
                            }
                        }
                    }
                    if let Some(report) =
                        engine.handle(message.event, message.at.saturating_duration_since(origin))
                    {
                        let started = Instant::now();
                        if publisher.publish(report).map_err(|e| e.to_string())? {
                            stats.diagnostics.bridge_submission.record(started.elapsed());
                            stats.changed_reports += 1;
                            stats.worst_input_to_report_ms = stats
                                .worst_input_to_report_ms
                                .max(message.at.elapsed().as_secs_f64() * 1000.0);
                        }
                    }
                }
                Err(RecvTimeoutError::Timeout) => {}
                Err(RecvTimeoutError::Disconnected) => {
                    return Err("Input capture disconnected".into());
                }
            }
            let now = Instant::now();
            if now >= next_tick {
                next_tick = next_report_deadline(next_tick, now, interval);
                // Consume calibration on the output owner, never the capture thread.
                let update = aim_updates.try_take();
                if let Some(aim) = update {
                    engine.update_aim(aim).map_err(str::to_owned)?;
                    pending_motion = None;
                    log_trace(&trace, &mut stats, TraceRecord::Calibration { at_us: micros(now.saturating_duration_since(origin)), aim });
                }
                let started = Instant::now();
                let report = engine.tick(now.saturating_duration_since(origin));
                let translation_time = started.elapsed();
                if engine.state() == ActivationState::Active {
                    stats.diagnostics.translation.record(translation_time);
                    stats.diagnostics.active_ticks += 1;
                    if let Some(previous) = last_active_tick.replace(now) {
                        stats.diagnostics.active_tick_interval.record(now.saturating_duration_since(previous));
                    }
                    if report.right.x().hypot(report.right.y()) > 0.0 {
                        stats.diagnostics.motion_ticks += 1;
                    }
                }
                if report.right.x().hypot(report.right.y()) >= 0.999 {
                    stats.full_deflection_ticks += 1;
                }
                let submitted = Instant::now();
                let changed = publisher.publish(report).map_err(|e| e.to_string())?;
                let submission_time = submitted.elapsed();
                if changed {
                    stats.diagnostics.bridge_submission.record(submission_time);
                    stats.changed_reports += 1;
                    if let Some(at) = pending_motion {
                        stats.diagnostics.motion_to_report.record(at.elapsed());
                        stats.worst_input_to_report_ms = stats
                            .worst_input_to_report_ms
                            .max(at.elapsed().as_secs_f64() * 1000.0);
                    }
                }
                if engine.state() == ActivationState::Active {
                    log_trace(&trace, &mut stats, TraceRecord::Tick { at_us: micros(now.saturating_duration_since(origin)), right: [report.right.x(), report.right.y()], lt: report.left_trigger.value(), translation_us: micros(translation_time), submission_us: if changed { micros(submission_time) } else { 0 }, changed });
                }
                if let Some(aim) = update {
                    stats.applied_aim = Some(aim);
                    immediate_snapshot = true;
                }
                pending_motion = None;
            }
            if immediate_snapshot || now >= next_snapshot {
                stats.report(engine.state(), engine.report());
                *shared.lock().unwrap_or_else(|e| e.into_inner()) = stats.clone();
                next_snapshot = now + SNAPSHOT_INTERVAL;
            }
        }
        Ok(())
    }
}

fn log_trace(trace: &Option<DiagnosticTraceWriter>, stats: &mut Snapshot, record: TraceRecord) {
    if let Some(writer) = trace
        && !writer.record(record)
    {
        stats.diagnostics.trace_dropped += 1;
    }
}

/// Preserve the scheduled cadence after a small delay; skip missed ticks rather
/// than emitting a burst of stale reports after a stall.
fn next_report_deadline(previous: Instant, now: Instant, interval: Duration) -> Instant {
    let next = previous + interval;
    if next <= now { now + interval } else { next }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn small_delays_do_not_accumulate_and_stalls_do_not_burst() {
        let origin = Instant::now();
        let period = Duration::from_millis(4);
        let due = origin + period;
        assert_eq!(next_report_deadline(due, due + Duration::from_millis(1), period), origin + period * 2);
        let late = due + Duration::from_millis(20);
        assert_eq!(next_report_deadline(due, late, period), late + period);
    }
}
