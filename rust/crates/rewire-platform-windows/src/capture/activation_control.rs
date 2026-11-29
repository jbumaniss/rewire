//! A single pending manual activation request, consumed only on the capture thread.
use std::sync::atomic::{AtomicBool, AtomicU8, Ordering};

#[derive(Default)]
pub struct ActivationControl {
    request: AtomicU8,
    selecting: AtomicBool,
    pub(super) desktop_pid: u32,
}

impl ActivationControl {
    pub fn new(desktop_pid: u32) -> Self {
        Self { desktop_pid, ..Self::default() }
    }

    pub fn request(&self, enabled: bool) {
        self.request.store(if enabled { 1 } else { 2 }, Ordering::Release);
    }

    pub fn selecting(&self) -> bool {
        self.selecting.load(Ordering::Acquire)
    }

    pub(super) fn take(&self) -> Option<bool> {
        match self.request.swap(0, Ordering::AcqRel) {
            1 => Some(true),
            2 => Some(false),
            _ => None,
        }
    }

    pub(super) fn set_selecting(&self, selecting: bool) {
        self.selecting.store(selecting, Ordering::Release);
    }
}
