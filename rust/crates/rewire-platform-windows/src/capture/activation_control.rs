//! A single pending manual activation request, consumed only on the capture thread.
use std::sync::atomic::{AtomicU8, Ordering};

#[derive(Default)]
pub struct ActivationControl {
    request: AtomicU8,
}

impl ActivationControl {
    pub fn request(&self, enabled: bool) {
        self.request.store(if enabled { 1 } else { 2 }, Ordering::Release);
    }

    pub(super) fn take(&self) -> Option<bool> {
        match self.request.swap(0, Ordering::AcqRel) {
            1 => Some(true),
            2 => Some(false),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn latest_manual_request_wins_and_is_consumed_once() {
        let control = ActivationControl::default();
        control.request(true);
        control.request(false);
        assert_eq!(control.take(), Some(false));
        assert_eq!(control.take(), None);
        control.request(true);
        assert_eq!(control.take(), Some(true));
    }
}
