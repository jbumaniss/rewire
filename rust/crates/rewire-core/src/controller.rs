//! Normalized controller reports, independent of backend encoding.
#[derive(Debug, Clone, Copy, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[repr(u8)]
pub enum Button {
    South,
    East,
    West,
    North,
    LeftShoulder,
    RightShoulder,
    LeftStick,
    RightStick,
    Menu,
    View,
    Guide,
    DpadUp,
    DpadDown,
    DpadLeft,
    DpadRight,
}

#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct Buttons(u16);

impl Button {
    pub const ALL: [Self; 15] = [
        Self::South,
        Self::East,
        Self::West,
        Self::North,
        Self::LeftShoulder,
        Self::RightShoulder,
        Self::LeftStick,
        Self::RightStick,
        Self::Menu,
        Self::View,
        Self::Guide,
        Self::DpadUp,
        Self::DpadDown,
        Self::DpadLeft,
        Self::DpadRight,
    ];
}

impl Buttons {
    pub fn set(&mut self, button: Button, pressed: bool) {
        let mask = 1u16 << button as u8;
        if pressed {
            self.0 |= mask;
        } else {
            self.0 &= !mask;
        }
    }

    pub fn contains(self, button: Button) -> bool {
        self.0 & (1u16 << button as u8) != 0
    }
}

#[derive(Debug, Default, Clone, Copy, PartialEq)]
pub struct Stick {
    x: f32,
    y: f32,
}

fn finite_clamp(value: f32, min: f32, max: f32) -> f32 {
    if value.is_finite() {
        value.clamp(min, max)
    } else {
        0.0
    }
}

impl Stick {
    /// Positive X is right, positive Y is up.
    pub fn new(x: f32, y: f32) -> Self {
        Self {
            x: finite_clamp(x, -1.0, 1.0),
            y: finite_clamp(y, -1.0, 1.0),
        }
    }

    pub fn x(self) -> f32 {
        self.x
    }

    pub fn y(self) -> f32 {
        self.y
    }
}

#[derive(Debug, Default, Clone, Copy, PartialEq)]
pub struct Trigger(f32);

impl Trigger {
    pub fn new(value: f32) -> Self {
        Self(finite_clamp(value, 0.0, 1.0))
    }

    pub fn value(self) -> f32 {
        self.0
    }
}

#[derive(Debug, Default, Clone, Copy, PartialEq)]
pub struct ControllerReport {
    pub buttons: Buttons,
    pub left: Stick,
    pub right: Stick,
    pub left_trigger: Trigger,
    pub right_trigger: Trigger,
}

/// Backend owns encoding and the actual controller resource.
pub trait ControllerOutput {
    type Error;

    fn send(&mut self, report: ControllerReport) -> Result<(), Self::Error>;

    fn neutralize(&mut self) -> Result<(), Self::Error> {
        self.send(ControllerReport::default())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn invalid_axes_are_sanitized_and_precision_preserved() {
        let stick = Stick::new(0.000_123, f32::NAN);
        assert_eq!(stick.x(), 0.000_123);
        assert_eq!(stick.y(), 0.0);
        assert_eq!(Stick::new(2.0, -2.0), Stick::new(1.0, -1.0));
        assert_eq!(Trigger::new(-1.0).value(), 0.0);
        assert_eq!(Trigger::new(2.0).value(), 1.0);
    }

    #[test]
    fn button_updates_are_independent() {
        let mut buttons = Buttons::default();
        buttons.set(Button::South, true);
        buttons.set(Button::Guide, true);
        buttons.set(Button::South, false);
        assert!(!buttons.contains(Button::South));
        assert!(buttons.contains(Button::Guide));
    }

    #[test]
    fn output_can_be_neutralized_without_hardware() {
        #[derive(Default)]
        struct FakeOutput(Vec<ControllerReport>);

        impl ControllerOutput for FakeOutput {
            type Error = std::convert::Infallible;

            fn send(&mut self, report: ControllerReport) -> Result<(), Self::Error> {
                self.0.push(report);
                Ok(())
            }
        }

        let mut output = FakeOutput::default();
        let report = ControllerReport {
            right: Stick::new(0.5, -0.5),
            ..ControllerReport::default()
        };
        output.send(report).unwrap();
        output.neutralize().unwrap();
        assert_eq!(output.0, [report, ControllerReport::default()]);
    }
}
