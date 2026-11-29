# Rewire Rust prototype

Personal non-commercial controller mapper. The Python application remains the runnable reference. The initial Windows target is Xbox Remote Play for GTA VI, with generic user-selected profiles for other games. No screen capture, automatic mode switching or game-specific logic.

## First hardware gate (Windows)

Close the Python mapper. Use the existing ViGEmBus driver. Install a stable Rust MSVC toolchain and the Microsoft C++ build tools if not already available. From this directory:

```powershell
cargo generate-lockfile
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
cargo run --locked -p rewire-probe
```

Open Windows Game Controllers (`joy.cpl`), inspect the new Xbox controller, enter `a`, `left`, `right`, or `trigger` in the probe console. Each manual test returns to neutral after one second. Enter `quit` for explicit unplug. Do not use the probe with a running game. The probe does not install drivers, suppress input or capture mouse motion. Abrupt process termination and actual Remote Play compatibility are not verified.

The lockfile needs one Cargo regeneration because the author environment has no Rust compiler or registry access. Commit that resolved lockfile and remove the CI bootstrap step before relying on reproducible locked builds.

See [architecture](../docs/rust/architecture.md), [migration plan](../docs/rust/migration-plan.md) and [verification ledger](../docs/rust/verification.md).

Next: raw input and focus handling, only after the hardware gate passes.
