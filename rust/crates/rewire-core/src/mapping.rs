//! Universal input bindings. No game or gameplay context.
use crate::controller::{Button, ControllerReport, Stick, Trigger};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(tag = "kind", content = "code")]
pub enum Input {
    Key(u16),
    Mouse(u8),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", content = "control")]
pub enum Control {
    Button(Button),
    LeftUp,
    LeftDown,
    LeftLeft,
    LeftRight,
    LeftTrigger,
    RightTrigger,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Binding {
    pub input: Input,
    pub control: Control,
}

#[derive(Default)]
pub struct Mapper {
    held: BTreeSet<Input>,
}

impl Mapper {
    pub fn set(&mut self, input: Input, down: bool) {
        if down {
            self.held.insert(input);
        } else {
            self.held.remove(&input);
        }
    }

    pub fn clear(&mut self) {
        self.held.clear();
    }

    pub fn control_active(&self, bindings: &[Binding], control: Control) -> bool {
        bindings.iter().any(|binding| binding.control == control && self.held.contains(&binding.input))
    }

    pub fn report(&self, bindings: &[Binding], right: Stick) -> ControllerReport {
        let mut report = ControllerReport {
            right,
            ..Default::default()
        };
        let (mut up, mut down, mut left, mut right) = (false, false, false, false);
        for binding in bindings.iter().filter(|b| self.held.contains(&b.input)) {
            match binding.control {
                Control::Button(button) => report.buttons.set(button, true),
                Control::LeftUp => up = true,
                Control::LeftDown => down = true,
                Control::LeftLeft => left = true,
                Control::LeftRight => right = true,
                Control::LeftTrigger => report.left_trigger = Trigger::new(1.0),
                Control::RightTrigger => report.right_trigger = Trigger::new(1.0),
            }
        }
        let x = (right as i8 - left as i8) as f32;
        let y = (up as i8 - down as i8) as f32;
        let magnitude = x.hypot(y).max(1.0);
        report.left = Stick::new(x / magnitude, y / magnitude);
        report
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn multiple_keys_bound_to_one_button_do_not_release_each_other() {
        let mut mapper = Mapper::default();
        let bindings = [1, 2].map(|code| Binding {
            input: Input::Key(code),
            control: Control::Button(Button::South),
        });
        mapper.set(Input::Key(1), true);
        mapper.set(Input::Key(2), true);
        mapper.set(Input::Key(1), false);
        assert!(
            mapper
                .report(&bindings, Stick::default())
                .buttons
                .contains(Button::South)
        );
        mapper.clear();
        assert_eq!(
            mapper.report(&bindings, Stick::default()),
            ControllerReport::default()
        );
    }
    #[test]
    fn diagonals_are_normalized_and_opposite_directions_cancel() {
        let bindings = [
            Binding {
                input: Input::Key(1),
                control: Control::LeftUp,
            },
            Binding {
                input: Input::Key(2),
                control: Control::LeftRight,
            },
            Binding {
                input: Input::Key(3),
                control: Control::LeftLeft,
            },
        ];
        let mut mapper = Mapper::default();
        mapper.set(Input::Key(1), true);
        mapper.set(Input::Key(2), true);
        let stick = mapper.report(&bindings, Stick::default()).left;
        assert!((stick.x().hypot(stick.y()) - 1.0).abs() < 0.00001);
        mapper.set(Input::Key(3), true);
        assert_eq!(
            mapper.report(&bindings, Stick::default()).left,
            Stick::new(0.0, 1.0)
        );
    }
}
