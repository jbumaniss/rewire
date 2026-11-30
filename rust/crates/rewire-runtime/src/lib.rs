//! Runtime composition and profile persistence.
#![forbid(unsafe_code)]
#[cfg(windows)]
pub mod session;
#[cfg(windows)]
pub mod desktop_link;
pub mod settings_io;
#[cfg(windows)]
pub mod diagnostics;
#[cfg(windows)]
mod diagnostic_trace_writer;

#[cfg(windows)]
mod policy;

#[cfg(windows)]
mod scheduler;

#[cfg(windows)]
mod snapshot;

#[cfg(windows)]
mod aim_update_mailbox;
