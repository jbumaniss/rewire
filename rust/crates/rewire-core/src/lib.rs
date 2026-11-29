//! Platform-independent Rewire domain foundation.
#![forbid(unsafe_code)]

pub mod activation;
pub mod aim;
pub mod controller;
pub mod engine;
pub mod mapping;
pub mod ownership;
pub mod profile;

/// Application-owned data directory under LOCALAPPDATA.
pub const APP_DIRECTORY: &str = "VirtualGamepadTranslator";
