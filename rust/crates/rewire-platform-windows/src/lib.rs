//! Native Windows platform integrations.
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(windows)]
pub mod xbox;
#[cfg(windows)]
pub mod capture;
