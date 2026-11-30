//! Platform-independent Rewire domain foundation.
#![forbid(unsafe_code)]

pub mod activation_service;
pub mod aim;
pub mod controller;
pub mod engine;
pub mod mapping;
mod motion_vector_estimator;
pub mod ownership;
pub mod profile;
pub mod response_curve;
mod tetik_measured_curve;
pub mod tetik_mouse_estimator;

/// Application-owned data directory under LOCALAPPDATA.
pub const APP_DIRECTORY: &str = "VirtualGamepadTranslator";
