//! Thread-local capture policy and input ownership.
use super::{ActivationControl, TimedEvent};
use super::window::{foreground, pressed, valid_identity};
use rewire_core::activation::{Activation, ActivationState, WindowIdentity};
use rewire_core::engine::InputEvent;
use rewire_core::mapping::Input;
use rewire_core::ownership::{Edge, Ownership};
use rewire_core::profile::Profile;
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::SyncSender;
use std::time::{Duration, Instant};

const SELECT_WINDOW_DELAY: Duration = Duration::from_secs(5);
const SELECT_WINDOW_LIMIT: Duration = Duration::from_secs(20);

pub(super) struct Context {
    activation: Activation,
    state: ActivationState,
    hotkey: u16,
    previous_hotkey: bool,
    control: Arc<ActivationControl>,
    select_at: Option<Instant>,
    ownership: Ownership,
    mapped: BTreeSet<Input>,
    sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>,
    failed: Arc<AtomicBool>,
}

thread_local! {
    static CONTEXT: RefCell<Option<Context>> = const { RefCell::new(None) };
}

impl Context {
    pub(super) fn hotkey(&self) -> u16 {
        self.hotkey
    }

    pub(super) fn bound_target(&self) -> Option<WindowIdentity> {
        self.activation.target()
    }

    pub(super) fn target(&self) -> Option<WindowIdentity> {
        if self.state == ActivationState::Active {
            self.activation.target()
        } else {
            None
        }
    }

    pub(super) fn motion(&mut self, dx: i32, dy: i32) {
        self.refresh(false);
        if self.state == ActivationState::Active {
            self.emit(InputEvent::Motion(dx, dy));
        }
    }

    fn emit(&mut self, event: InputEvent) -> bool {
        if self
            .sender
            .try_send(TimedEvent {
                at: Instant::now(),
                event,
            })
            .is_err()
        {
            self.failed.store(true, Ordering::Release);
            self.activation.disarm();
            self.state = ActivationState::Disarmed;
            return false;
        }
        true
    }

    pub(super) fn refresh(&mut self, poll_hotkey: bool) {
        let halted = self.failed.load(Ordering::Acquire) || self.stopping.load(Ordering::Acquire);
        let mut hotkey_edge = false;
        if poll_hotkey {
            let down = pressed(self.hotkey);
            hotkey_edge = down && !self.previous_hotkey;
            self.previous_hotkey = down;
        }
        let foreground = foreground().filter(|window| window.process_id != self.control.desktop_pid);
        if let Some(target) = self.activation.target()
            && !valid_identity(target)
        {
            self.activation.invalidate(target);
        }
        let next = if halted {
            self.activation.disarm();
            self.select_at = None;
            self.control.set_selecting(false);
            ActivationState::Disarmed
        } else {
            // The hotkey can complete or cancel a pending manual selection.
            let mut state = self.activation.update(self.previous_hotkey, foreground);
            if hotkey_edge {
                self.select_at = None;
            }
            match self.control.take() {
                Some(false) => {
                    self.select_at = None;
                    self.activation.disarm();
                    state = self.activation.update(self.previous_hotkey, foreground);
                }
                Some(true) if self.activation.target().is_none() => {
                    self.select_at = Some(Instant::now() + SELECT_WINDOW_DELAY);
                }
                _ => {}
            }
            if let Some(deadline) = self.select_at {
                let now = Instant::now();
                if now >= deadline + SELECT_WINDOW_LIMIT - SELECT_WINDOW_DELAY {
                    self.select_at = None;
                } else if now >= deadline && foreground.is_some() {
                    // Do not silently cancel while the desktop still has focus.
                    self.select_at = None;
                    self.activation.bind(foreground);
                    state = self.activation.update(self.previous_hotkey, foreground);
                }
            }
            self.control.set_selecting(self.select_at.is_some());
            state
        };
        if next != self.state {
            self.state = next;
            self.emit(InputEvent::Activation(next));
        }
    }

    pub(super) fn button(&mut self, input: Input, down: bool, passthrough: bool) -> bool {
        self.refresh(false);
        let capture =
            !passthrough && self.state == ActivationState::Active && self.mapped.contains(&input);
        match self.ownership.edge(input, down, capture) {
            Edge::Pass => false,
            Edge::Suppress => true,
            Edge::Press => {
                if self.emit(InputEvent::Button(input, true)) {
                    true
                } else {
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

pub(super) fn with_context<T>(f: impl FnOnce(&mut Context) -> T) -> Option<T> {
    CONTEXT.with(|cell| {
        let mut ctx = cell.try_borrow_mut().ok()?;
        ctx.as_mut().map(f)
    })
}

pub(super) fn install(
    profile: &Profile,
    hotkey: u16,
    sender: SyncSender<TimedEvent>,
    stopping: Arc<AtomicBool>,
    failed: Arc<AtomicBool>,
    control: Arc<ActivationControl>,
) {
    let mapped: BTreeSet<_> = profile.bindings.iter().map(|b| b.input).collect();
    let mut ownership = Ownership::default();
    for input in &mapped {
        let code = match input {
            Input::Key(code) => *code,
            Input::Mouse(n) => match n {
                1 => 1,
                2 => 2,
                3 => 4,
                4 => 5,
                5 => 6,
                _ => 0,
            },
        };
        if pressed(code) {
            ownership.edge(*input, true, false);
        }
    }
    let mut activation = Activation::new(std::process::id());
    let initial_hotkey = pressed(hotkey);
    activation.update(initial_hotkey, None);
    CONTEXT.with(|cell| {
        *cell.borrow_mut() = Some(Context {
            activation,
            state: ActivationState::Disarmed,
            hotkey,
            previous_hotkey: initial_hotkey,
            control,
            select_at: None,
            ownership,
            mapped,
            sender,
            stopping: stopping.clone(),
            failed: failed.clone(),
        });
    });
}

pub(super) fn clear() {
    CONTEXT.with(|ctx| *ctx.borrow_mut() = None);
}
