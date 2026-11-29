use rewire_core::controller::{Button, ControllerOutput, ControllerReport};
use vigem_rust::{Client, ClientError, TargetHandle, X360Button, X360Report, Xbox360};

/// A single owned virtual Xbox controller. Keep the client alive until after
/// the target is released; the runtime must never clone the target.
pub struct XboxOutput {
    target: TargetHandle<Xbox360>,
    _client: Client,
}

impl XboxOutput {
    pub fn connect() -> Result<Self, ClientError> {
        let client = Client::connect()?;
        let target = client.new_x360_target().plug()?.wait_for_ready()?;
        let mut output = Self {
            target,
            _client: client,
        };
        output.neutralize()?;
        Ok(output)
    }

    /// Always attempt unplug, even if sending the neutral report fails.
    pub fn close(mut self) -> Result<(), ClientError> {
        let neutral = self.neutralize();
        let unplug = self.target.unplug();
        neutral.and(unplug)
    }
}

impl ControllerOutput for XboxOutput {
    type Error = ClientError;

    fn send(&mut self, report: ControllerReport) -> Result<(), Self::Error> {
        self.target.update(&encode(report))
    }
}

fn axis(value: f32) -> i16 {
    let scale = if value < 0.0 { 32768.0 } else { 32767.0 };
    (value * scale).round() as i16
}

fn encode(report: ControllerReport) -> X360Report {
    let mut buttons = X360Button::empty();
    for (button, flag) in [
        (Button::South, X360Button::A),
        (Button::East, X360Button::B),
        (Button::West, X360Button::X),
        (Button::North, X360Button::Y),
        (Button::LeftShoulder, X360Button::LEFT_SHOULDER),
        (Button::RightShoulder, X360Button::RIGHT_SHOULDER),
        (Button::LeftStick, X360Button::LEFT_THUMB),
        (Button::RightStick, X360Button::RIGHT_THUMB),
        (Button::Menu, X360Button::START),
        (Button::View, X360Button::BACK),
        (Button::Guide, X360Button::GUIDE),
        (Button::DpadUp, X360Button::DPAD_UP),
        (Button::DpadDown, X360Button::DPAD_DOWN),
        (Button::DpadLeft, X360Button::DPAD_LEFT),
        (Button::DpadRight, X360Button::DPAD_RIGHT),
    ] {
        buttons.set(flag, report.buttons.contains(button));
    }
    // Touchpad is a DS4-only control, not an alias for Xbox View.
    X360Report {
        buttons,
        left_trigger: (report.left_trigger.value() * 255.0).round() as u8,
        right_trigger: (report.right_trigger.value() * 255.0).round() as u8,
        thumb_lx: axis(report.left.x()),
        thumb_ly: axis(report.left.y()),
        thumb_rx: axis(report.right.x()),
        thumb_ry: axis(report.right.y()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rewire_core::controller::{Stick, Trigger};

    #[test]
    fn neutral_report_is_native_default() {
        assert_eq!(encode(ControllerReport::default()), X360Report::default());
    }

    #[test]
    fn uses_full_signed_axis_range_and_preserves_small_motion() {
        let report = ControllerReport {
            left: Stick::new(-1.0, 1.0),
            right: Stick::new(0.000_123, -0.000_123),
            left_trigger: Trigger::new(0.5),
            right_trigger: Trigger::new(1.0),
            ..ControllerReport::default()
        };
        let native = encode(report);
        assert_eq!((native.thumb_lx, native.thumb_ly), (i16::MIN, i16::MAX));
        assert_eq!((native.thumb_rx, native.thumb_ry), (4, -4));
        assert_eq!((native.left_trigger, native.right_trigger), (128, 255));
    }

    #[test]
    fn maps_buttons_without_aliasing_unsupported_controls() {
        let mut report = ControllerReport::default();
        report.buttons.set(Button::South, true);
        report.buttons.set(Button::View, true);
        report.buttons.set(Button::DpadLeft, true);
        report.buttons.set(Button::Touchpad, true);
        assert_eq!(
            encode(report).buttons,
            X360Button::A | X360Button::BACK | X360Button::DPAD_LEFT
        );
        report.buttons.set(Button::View, false);
        assert!(!encode(report).buttons.contains(X360Button::BACK));
    }
}
