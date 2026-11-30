//! Platform-independent global activation policy.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ActivationState {
    Disarmed,
    Active,
}

#[derive(Debug)]
pub struct ActivationService {
    state: ActivationState,
}

impl Default for ActivationService {
    fn default() -> Self {
        Self { state: ActivationState::Disarmed }
    }
}

impl ActivationService {
    pub fn state(&self) -> ActivationState {
        self.state
    }

    pub fn set_enabled(&mut self, enabled: bool) {
        self.state = if enabled {
            ActivationState::Active
        } else {
            ActivationState::Disarmed
        };
    }

    pub fn toggle(&mut self) {
        self.set_enabled(self.state != ActivationState::Active);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn global_activation_has_no_window_identity() {
        let mut activation = ActivationService::default();
        assert_eq!(activation.state(), ActivationState::Disarmed);
        activation.toggle();
        assert_eq!(activation.state(), ActivationState::Active);
        activation.toggle();
        assert_eq!(activation.state(), ActivationState::Disarmed);
    }

    #[test]
    fn manual_requests_and_hotkey_share_state() {
        let mut activation = ActivationService::default();
        activation.set_enabled(true);
        activation.set_enabled(true);
        assert_eq!(activation.state(), ActivationState::Active);
        activation.toggle();
        assert_eq!(activation.state(), ActivationState::Disarmed);
        activation.set_enabled(false);
        assert_eq!(activation.state(), ActivationState::Disarmed);
        activation.toggle();
        assert_eq!(activation.state(), ActivationState::Active);
    }
}
