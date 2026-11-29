//! VGT-owned bridge protocol, independent of any driver ABI.
use rewire_core::controller::{Button, ControllerReport};

#[cfg(windows)]
pub(crate) const PROTOCOL: &str = "VGT/1";
pub(crate) const BUTTON_ORDER: [Button; 15] = [
    Button::South,
    Button::East,
    Button::West,
    Button::North,
    Button::LeftShoulder,
    Button::RightShoulder,
    Button::View,
    Button::Menu,
    Button::LeftStick,
    Button::RightStick,
    Button::Guide,
    Button::DpadUp,
    Button::DpadDown,
    Button::DpadLeft,
    Button::DpadRight,
];

/// Single line: mask, four signed axes (Y up), two unsigned triggers.
/// This is our protocol, not HIDMaestro's private shared-memory contract.
pub(crate) fn encode(report: ControllerReport) -> String {
    let mask = BUTTON_ORDER
        .iter()
        .enumerate()
        .fold(0u16, |mask, (i, button)| {
            mask | if report.buttons.contains(*button) {
                1 << i
            } else {
                0
            }
        });
    format!(
        "report {} {} {} {} {} {} {}",
        mask,
        report.left.x(),
        report.left.y(),
        report.right.x(),
        report.right.y(),
        report.left_trigger.value(),
        report.right_trigger.value(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use rewire_core::controller::{Stick, Trigger};

    #[test]
    fn neutral_is_an_explicit_report() {
        assert_eq!(encode(ControllerReport::default()), "report 0 0 0 0 0 0 0");
    }

    #[test]
    fn precise_axes_and_independent_triggers_survive_wire_encoding() {
        let mut report = ControllerReport {
            left: Stick::new(-1.0, 1.0),
            right: Stick::new(0.000_123, -0.000_123),
            left_trigger: Trigger::new(0.5),
            right_trigger: Trigger::new(1.0),
            ..Default::default()
        };
        report.buttons.set(Button::South, true);
        report.buttons.set(Button::DpadLeft, true);
        assert_eq!(encode(report), "report 8193 -1 1 0.000123 -0.000123 0.5 1");
    }
}
