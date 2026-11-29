//! Low-rate application state projection.
use rewire_core::activation::ActivationState;
use rewire_core::controller::{Button, ControllerReport};
use rewire_core::mapping::Input;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Snapshot {
    pub phase: String,
    pub error: Option<String>,
    pub buttons: Vec<Button>,
    pub left: [f32; 2],
    pub right: [f32; 2],
    pub triggers: [f32; 2],
    pub input_events: u64,
    #[serde(default)]
    pub target_window: Option<String>,
    #[serde(default)]
    pub keyboard_presses: u64,
    #[serde(default)]
    pub mouse_presses: u64,
    #[serde(default)]
    pub last_press: Option<Input>,
    pub changed_reports: u64,
    pub worst_input_to_report_ms: f64,
}

impl Default for Snapshot {
    fn default() -> Self {
        Self {
            phase: "Stopped".into(),
            error: None,
            buttons: Vec::new(),
            left: [0.0; 2],
            right: [0.0; 2],
            triggers: [0.0; 2],
            input_events: 0,
            target_window: None,
            keyboard_presses: 0,
            mouse_presses: 0,
            last_press: None,
            changed_reports: 0,
            worst_input_to_report_ms: 0.0,
        }
    }
}

impl Snapshot {
    pub(crate) fn report(&mut self, state: ActivationState, report: ControllerReport) {
        self.phase = match state {
            ActivationState::Disarmed => "Disarmed",
            ActivationState::ArmedAway => "Armed away",
            ActivationState::Active => "Active",
        }.into();
        self.buttons = Button::ALL
            .into_iter()
            .filter(|b| report.buttons.contains(*b))
            .collect();
        self.left = [report.left.x(), report.left.y()];
        self.right = [report.right.x(), report.right.y()];
        self.triggers = [report.left_trigger.value(), report.right_trigger.value()];
    }
}
