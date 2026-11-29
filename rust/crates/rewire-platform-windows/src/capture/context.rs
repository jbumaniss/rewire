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
    hotkey_pending: bool,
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

    pub(super) fn hotkey_event(&mut self, down: bool) {
        if down && !self.previous_hotkey {
            self.hotkey_pending = true;
        }
        self.previous_hotkey = down;
        self.refresh();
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
        self.refresh();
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

    pub(super) fn refresh(&mut self) {
        let halted = self.failed.load(Ordering::Acquire) || self.stopping.load(Ordering::Acquire);
        let hotkey_edge = std::mem::take(&mut self.hotkey_pending);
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
            if hotkey_edge {
                if self.select_at.take().is_some() {
                    // A focused external window can complete pending selection.
                    // Pressing the shortcut in the desktop cancels it instead.
                    if foreground.is_some() {
                        self.activation.bind(foreground);
                    }
                } else if self.activation.target().is_none() && foreground.is_none() {
                    self.select_at = Some(Instant::now() + SELECT_WINDOW_DELAY);
                } else {
                    self.activation.toggle(foreground);
                }
            }
            let mut state = self.activation.state(foreground);
            match self.control.take() {
                Some(false) => {
                    self.select_at = None;
                    self.activation.disarm();
                    state = self.activation.state(foreground);
                }
                Some(true) => {
                    if self.activation.arm_selected() {
                        self.select_at = None;
                        state = self.activation.state(foreground);
                    } else {
                        self.select_at = Some(Instant::now() + SELECT_WINDOW_DELAY);
                    }
                }
                None => {}
            }
            if let Some(deadline) = self.select_at {
                let now = Instant::now();
                if now >= deadline + SELECT_WINDOW_LIMIT - SELECT_WINDOW_DELAY {
                    self.select_at = None;
                } else if now >= deadline && foreground.is_some() {
                    // Do not silently cancel while the desktop still has focus.
                    self.select_at = None;
                    self.activation.bind(foreground);
                    state = self.activation.state(foreground);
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
        self.refresh();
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
    let activation = Activation::new(std::process::id());
    let initial_hotkey = pressed(hotkey);
    CONTEXT.with(|cell| {
        *cell.borrow_mut() = Some(Context {
            activation,
            state: ActivationState::Disarmed,
            hotkey,
            previous_hotkey: initial_hotkey,
            hotkey_pending: false,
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
