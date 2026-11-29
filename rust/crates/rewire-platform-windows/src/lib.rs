//! Native Windows platform integrations.
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(windows)]
pub mod capture;
#[cfg(windows)]
pub mod hidmaestro;
#[cfg(any(windows, test))]
mod report_wire;

#[cfg(windows)]
mod lease;
