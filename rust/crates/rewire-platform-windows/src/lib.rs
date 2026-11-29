//! Native Windows controller adapter. No input hooks or game-specific logic.
#![forbid(unsafe_code)]

#[cfg(windows)]
pub mod xbox;
