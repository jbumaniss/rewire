//! Runtime composition and profile persistence.
#![forbid(unsafe_code)]
pub mod settings_io;
#[cfg(windows)]
pub mod session;

#[cfg(windows)]
mod policy;

#[cfg(windows)]
mod scheduler;

#[cfg(windows)]
mod snapshot;
