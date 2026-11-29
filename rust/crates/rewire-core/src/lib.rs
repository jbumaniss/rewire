//! Platform-independent Rewire domain foundation.
#![forbid(unsafe_code)]

pub mod activation;
pub mod controller;
pub mod aim;
pub mod mapping;
pub mod profile;
pub mod ownership;
pub mod engine;

/// Application-owned data directory under LOCALAPPDATA.
pub const APP_DIRECTORY: &str = "VirtualGamepadTranslator";
