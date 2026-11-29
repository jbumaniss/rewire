/// Opaque identity of a foreground window. The platform adapter must
/// invalidate the identity when the window is destroyed.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct WindowIdentity {
    pub handle: usize,
    pub process_id: u32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ActivationState {
    Disarmed,
    ArmedAway,
    Active,
}

#[derive(Debug)]
pub struct Activation {
    own_process_id: u32,
    target: Option<WindowIdentity>,
    armed: bool,
    hotkey_down: bool,
}

impl Activation {
    pub fn new(own_process_id: u32) -> Self {
        Self {
            own_process_id,
            target: None,
            armed: false,
            hotkey_down: false,
        }
    }

    pub fn update(
        &mut self,
        hotkey_down: bool,
        foreground: Option<WindowIdentity>,
    ) -> ActivationState {
        if hotkey_down && !self.hotkey_down {
            self.toggle(foreground);
        }
        self.hotkey_down = hotkey_down;
        self.state(foreground)
    }

    pub fn state(&self, foreground: Option<WindowIdentity>) -> ActivationState {
        match self.target.filter(|_| self.armed) {
            None => ActivationState::Disarmed,
            Some(target) if Some(target) == foreground => ActivationState::Active,
            Some(_) => ActivationState::ArmedAway,
        }
    }

    pub fn toggle(&mut self, foreground: Option<WindowIdentity>) {
        if self.armed {
            self.disarm();
        } else if self.target.is_some() {
            self.armed = true;
        } else {
            self.bind(foreground);
        }
    }

    pub fn arm_selected(&mut self) -> bool {
        self.armed = self.target.is_some();
        self.armed
    }

    /// Bind an explicitly selected window, using the same validation as the hotkey.
    pub fn bind(&mut self, foreground: Option<WindowIdentity>) {
        self.target = foreground.filter(|window| {
            window.handle != 0
                && window.process_id != 0
                && window.process_id != self.own_process_id
        });
        self.armed = self.target.is_some();
    }

    pub fn target(&self) -> Option<WindowIdentity> {
        self.target
    }

    pub fn disarm(&mut self) {
        self.armed = false;
    }

    pub fn invalidate(&mut self, window: WindowIdentity) {
        if self.target == Some(window) {
            self.target = None;
            self.disarm();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const GAME: WindowIdentity = WindowIdentity {
        handle: 10,
        process_id: 20,
    };
    const OTHER: WindowIdentity = WindowIdentity {
        handle: 11,
        process_id: 20,
    };

    #[test]
    fn binds_only_selected_window_and_disarms_on_next_edge() {
        let mut activation = Activation::new(99);
        assert_eq!(activation.update(true, Some(GAME)), ActivationState::Active);
        assert_eq!(
            activation.update(true, Some(OTHER)),
            ActivationState::ArmedAway
        );
        assert_eq!(
            activation.update(false, Some(GAME)),
            ActivationState::Active
        );
        assert_eq!(
            activation.update(true, Some(OTHER)),
            ActivationState::Disarmed
        );
    }

    #[test]
    fn hotkey_rearms_remembered_window_from_unrelated_foreground() {
        let mut activation = Activation::new(99);
        activation.update(true, Some(GAME));
        activation.update(false, Some(OTHER));
        assert_eq!(activation.update(true, Some(OTHER)), ActivationState::Disarmed);
        activation.update(false, Some(OTHER));
        assert_eq!(activation.update(true, Some(OTHER)), ActivationState::ArmedAway);
        assert_eq!(activation.target(), Some(GAME));
        assert_eq!(activation.state(Some(GAME)), ActivationState::Active);
    }

    #[test]
    fn refuses_own_process_and_missing_window() {
        let mut activation = Activation::new(20);
        assert_eq!(
            activation.update(true, Some(GAME)),
            ActivationState::Disarmed
        );
        activation.update(false, None);
        assert_eq!(activation.update(true, None), ActivationState::Disarmed);
    }

    #[test]
    fn manual_binding_and_hotkey_share_the_same_target() {
        let mut activation = Activation::new(99);
        activation.bind(Some(GAME));
        assert_eq!(activation.update(false, Some(OTHER)), ActivationState::ArmedAway);
        assert_eq!(activation.update(false, Some(GAME)), ActivationState::Active);
        assert_eq!(activation.update(true, Some(GAME)), ActivationState::Disarmed);
        activation.bind(Some(GAME));
        activation.disarm();
        assert_eq!(activation.update(false, Some(GAME)), ActivationState::Disarmed);
    }

    #[test]
    fn invalidated_window_cannot_resume() {
        let mut activation = Activation::new(99);
        activation.update(true, Some(GAME));
        activation.invalidate(GAME);
        assert_eq!(
            activation.update(true, Some(GAME)),
            ActivationState::Disarmed
        );
    }
}
