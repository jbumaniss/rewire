//! Request a finer process timer resolution only for the runtime session.
use windows_sys::Win32::Media::{timeBeginPeriod, timeEndPeriod};

const PERIOD_MS: u32 = 1;

pub struct TimerResolutionGuard {
    acquired: bool,
}

impl TimerResolutionGuard {
    pub fn request() -> Self {
        // SAFETY: documented multimedia timer API, paired on success in Drop.
        let acquired = unsafe { timeBeginPeriod(PERIOD_MS) } == 0;
        Self { acquired }
    }

    pub fn acquired(&self) -> bool {
        self.acquired
    }
}

impl Drop for TimerResolutionGuard {
    fn drop(&mut self) {
        if self.acquired {
            // SAFETY: balances the successful request with the same period.
            unsafe { timeEndPeriod(PERIOD_MS) };
        }
    }
}
