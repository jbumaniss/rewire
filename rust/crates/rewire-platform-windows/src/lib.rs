//! Native Windows platform integrations.
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(windows)]
pub mod capture;
#[cfg(windows)]
pub mod hidmaestro;
#[cfg(windows)]
pub mod timer_resolution_guard;
#[cfg(any(windows, test))]
mod report_wire;

#[cfg(windows)]
mod lease;
