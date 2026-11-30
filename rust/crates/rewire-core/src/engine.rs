//! Deterministic runtime state machine. The scheduler and platform are external.
use crate::activation_service::ActivationState;
use crate::aim::{Aim, AimSettings};
use crate::controller::{ControllerOutput, ControllerReport, Stick};
use crate::mapping::{Control, Input, Mapper};
use crate::profile::Profile;
use std::time::Duration;

#[derive(Debug, Clone, Copy)]
pub enum InputEvent {
    Activation(ActivationState),
    Button(Input, bool),
    Motion(i32, i32),
}

pub struct Engine {
    profile: Profile,
    state: ActivationState,
    mapper: Mapper,
    aim: Aim,
    right: Stick,
}

impl Engine {
    pub fn new(profile: Profile) -> Self {
        Self {
            profile,
            state: ActivationState::Disarmed,
            mapper: Mapper::default(),
            aim: Aim::default(),
            right: Stick::default(),
        }
    }

    pub fn state(&self) -> ActivationState {
        self.state
    }

    pub fn report(&self) -> ControllerReport {
        if self.state != ActivationState::Active {
            ControllerReport::default()
        } else {
            self.mapper.report(&self.profile.bindings, self.right)
        }
    }

    /// Button transitions are reported immediately; motion is consumed by tick.
    pub fn handle(&mut self, event: InputEvent, at: Duration) -> Option<ControllerReport> {
        match event {
            InputEvent::Activation(state) => {
                if state != self.state {
                    self.state = state;
                    self.mapper.clear();
                    self.aim.clear();
                    if state == ActivationState::Active && self.profile.aim.tetik.is_some() {
                        self.aim.begin_measured(at);
                    }
                    self.right = Stick::default();
                    Some(self.report())
                } else {
                    None
                }
            }
            InputEvent::Button(input, down) if self.state == ActivationState::Active => {
                self.mapper.set(input, down);
                Some(self.report())
            }
            InputEvent::Motion(dx, dy) if self.state == ActivationState::Active => {
                self.aim.feed(at, dx, dy, self.profile.aim);
                None
            }
            _ => None,
        }
    }

    pub fn tick(&mut self, now: Duration) -> ControllerReport {
        if self.state == ActivationState::Active {
            let trigger = self.mapper.control_active(&self.profile.bindings, Control::LeftTrigger);
            self.right = self.aim.tick_with_trigger(now, self.profile.aim, trigger);
        }
        self.report()
    }

    /// Replace only calibration, without changing activation or button ownership.
    /// Discard pre-update mouse samples so no old motion is reinterpreted.
    pub fn update_aim(&mut self, settings: AimSettings) -> Result<(), &'static str> {
        if !settings.valid() {
            return Err("Invalid mouse calibration");
        }
        if self.profile.aim != settings {
            self.profile.aim = settings;
            self.aim.clear();
            self.right = Stick::default();
        }
        Ok(())
    }

    /// Profile replacement is allowed only while disarmed and with cleared input.
    pub fn replace_profile(&mut self, profile: Profile) -> ControllerReport {
        self.handle(
            InputEvent::Activation(ActivationState::Disarmed),
            Duration::ZERO,
        );
        self.profile = profile;
        self.mapper.clear();
        self.aim.clear();
        self.right = Stick::default();
        self.report()
    }
}

/// Send changed reports only. The first report and explicit neutralization
/// always reach the backend; never cache a failed submission.
pub struct Publisher<T> {
    output: T,
    last: Option<ControllerReport>,
}

impl<T: ControllerOutput> Publisher<T> {
    pub fn new(output: T) -> Self {
        Self { output, last: None }
    }
    pub fn publish(&mut self, report: ControllerReport) -> Result<bool, T::Error> {
        if self.last == Some(report) {
            return Ok(false);
        }
        self.output.send(report)?;
        self.last = Some(report);
        Ok(true)
    }
    pub fn neutralize(&mut self) -> Result<(), T::Error> {
        self.output.neutralize()?;
        self.last = Some(ControllerReport::default());
        Ok(())
    }
    pub fn into_inner(self) -> T {
        self.output
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::controller::Button;

    #[derive(Default)]
    struct Output {
        reports: Vec<ControllerReport>,
        fail: bool,
    }
    impl ControllerOutput for Output {
        type Error = &'static str;
        fn send(&mut self, report: ControllerReport) -> Result<(), Self::Error> {
            if self.fail {
                self.fail = false;
                return Err("driver error");
            }
            self.reports.push(report);
            Ok(())
        }
    }

    #[test]
    fn short_press_and_release_produce_distinct_reports_before_tick() {
        let mut engine = Engine::new(Profile::generic());
        let mut out = Publisher::new(Output::default());
        engine.handle(
            InputEvent::Activation(ActivationState::Active),
            Duration::ZERO,
        );
        for down in [true, false] {
            out.publish(
                engine
                    .handle(InputEvent::Button(Input::Key(0x20), down), Duration::ZERO)
                    .unwrap(),
            )
            .unwrap();
        }
        let reports = out.into_inner().reports;
        assert!(reports[0].buttons.contains(Button::South));
        assert_eq!(reports[1], ControllerReport::default());
    }

    #[test]
    fn deactivation_clears_every_transient_input() {
        let mut engine = Engine::new(Profile::generic());
        engine.handle(
            InputEvent::Activation(ActivationState::Active),
            Duration::ZERO,
        );
        engine.handle(InputEvent::Button(Input::Key(0x57), true), Duration::ZERO);
        engine.handle(InputEvent::Motion(50, -10), Duration::ZERO);
        assert_ne!(
            engine.tick(Duration::from_millis(4)),
            ControllerReport::default()
        );
        assert_eq!(
            engine.handle(
                InputEvent::Activation(ActivationState::Disarmed),
                Duration::ZERO
            ),
            Some(ControllerReport::default())
        );
        engine.handle(
            InputEvent::Activation(ActivationState::Active),
            Duration::ZERO,
        );
        assert_eq!(
            engine.tick(Duration::from_millis(4)),
            ControllerReport::default()
        );
    }

    #[test]
    fn replacing_profile_disarms_and_never_reinterprets_held_key() {
        let mut engine = Engine::new(Profile::generic());
        engine.handle(
            InputEvent::Activation(ActivationState::Active),
            Duration::ZERO,
        );
        engine.handle(InputEvent::Button(Input::Key(0x20), true), Duration::ZERO);
        assert_eq!(
            engine.replace_profile(Profile::generic()),
            ControllerReport::default()
        );
        assert_eq!(engine.state(), ActivationState::Disarmed);
        engine.handle(
            InputEvent::Activation(ActivationState::Active),
            Duration::ZERO,
        );
        assert_eq!(engine.report(), ControllerReport::default());
    }

    #[test]
    fn left_trigger_gain_follows_mapping_not_physical_mouse_button() {
        let mut profile = Profile::generic();
        profile.aim.left_trigger_gain = 1.5;
        profile.aim.smoothing_ms = 0.0;
        let mut engine = Engine::new(profile);
        engine.handle(InputEvent::Activation(ActivationState::Active), Duration::ZERO);
        engine.handle(InputEvent::Motion(20, 0), Duration::ZERO);
        let normal = engine.tick(Duration::from_millis(1)).right.x();
        // Z and right mouse button both map to LT in the generic profile.
        engine.handle(InputEvent::Button(Input::Key(0x5A), true), Duration::from_millis(2));
        let boosted = engine.tick(Duration::from_millis(2)).right.x();
        assert!((boosted - normal * 1.5).abs() < 0.000001);
        engine.handle(InputEvent::Button(Input::Mouse(2), true), Duration::from_millis(3));
        engine.handle(InputEvent::Button(Input::Key(0x5A), false), Duration::from_millis(3));
        assert_eq!(engine.tick(Duration::from_millis(3)).right.x(), boosted);
        engine.handle(InputEvent::Button(Input::Mouse(2), false), Duration::from_millis(4));
        assert_eq!(engine.tick(Duration::from_millis(4)).right.x(), normal);
    }

    #[test]
    fn live_calibration_clears_only_motion_and_preserves_held_buttons() {
        let mut engine = Engine::new(Profile::generic());
        engine.handle(InputEvent::Activation(ActivationState::Active), Duration::ZERO);
        engine.handle(InputEvent::Button(Input::Key(0x20), true), Duration::ZERO);
        engine.handle(InputEvent::Motion(50, 0), Duration::ZERO);
        assert!(engine.tick(Duration::from_millis(1)).right.x() > 0.0);
        let changed = AimSettings { fast_turn_gain: 2.0, ..AimSettings::default() };
        engine.update_aim(changed).unwrap();
        assert_eq!(engine.state(), ActivationState::Active);
        assert!(engine.report().buttons.contains(Button::South));
        assert_eq!(engine.tick(Duration::from_millis(2)).right, Stick::default());
        assert!(engine.update_aim(AimSettings { fast_turn_gain: 0.0, ..changed }).is_err());
        engine.handle(InputEvent::Button(Input::Key(0x20), false), Duration::from_millis(3));
        assert_eq!(engine.report(), ControllerReport::default());
    }

    #[test]
    fn failed_submission_is_not_cached_and_neutral_is_explicit() {
        let mut out = Publisher::new(Output {
            fail: true,
            ..Default::default()
        });
        let mut report = ControllerReport::default();
        report.buttons.set(Button::South, true);
        assert!(out.publish(report).is_err());
        assert!(out.publish(report).unwrap());
        assert!(!out.publish(report).unwrap());
        out.neutralize().unwrap();
        assert_eq!(
            out.into_inner().reports,
            [report, ControllerReport::default()]
        );
    }
}
