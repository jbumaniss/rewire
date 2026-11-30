//! Latest-wins calibration mailbox, consumed only by the report worker.
use rewire_core::aim::AimSettings;
use std::sync::Mutex;

#[derive(Default)]
pub(crate) struct AimUpdateMailbox {
    pending: Mutex<Option<AimSettings>>,
}

impl AimUpdateMailbox {
    pub(crate) fn request(&self, aim: AimSettings) -> Result<(), String> {
        if !aim.valid() {
            return Err("Invalid mouse calibration".into());
        }
        *self.pending.lock().unwrap_or_else(|e| e.into_inner()) = Some(aim);
        Ok(())
    }

    pub(crate) fn try_take(&self) -> Option<AimSettings> {
        // The real-time report path never waits for the desktop command thread.
        self.pending.try_lock().ok()?.take()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn latest_valid_calibration_wins_and_invalid_draft_is_rejected() {
        let mailbox = AimUpdateMailbox::default();
        let first = AimSettings { fast_turn_gain: 1.5, ..AimSettings::default() };
        let second = AimSettings { fast_turn_gain: 2.0, ..first };
        mailbox.request(first).unwrap();
        mailbox.request(second).unwrap();
        assert!(mailbox.request(AimSettings { fast_turn_gain: 0.0, ..second }).is_err());
        assert_eq!(mailbox.try_take(), Some(second));
        assert_eq!(mailbox.try_take(), None);
    }
}
