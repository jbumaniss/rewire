# Virtual Gamepad Translator (VGT)

Windows keyboard/mouse-to-virtual Xbox controller translator, implemented in Rust. Generic, explicitly selected profiles; no game detection or automatic gameplay logic.

This branch is the native VGT implementation. See [native build and verification instructions](rust/README.md), [architecture](docs/rust/architecture.md) and [driver decision](docs/rust/driver-decision.md). The current implementation is not yet compiled or hardware-verified.

The original Python implementation remains on `feature/modular-xbox-foundation` for reference and rollback. Do not run both mappers together. The original MIT license and attribution remain in effect.
