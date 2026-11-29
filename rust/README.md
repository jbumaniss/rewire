# Rewire Native — personal prototype

Universal Windows keyboard/mouse-to-Xbox controller mapper. GTA VI is the first acceptance case, not embedded logic. Existing Python code is a separate reference and rollback path; do not start both apps at once.

## Prerequisites

- Windows x64, existing working ViGEmBus driver (no reinstall).
- Rust stable MSVC toolchain and Microsoft C++ Build Tools / Windows SDK.
- Only for desktop: Node 22 and WebView2. See [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

## First build, from rust/

```powershell
cargo generate-lockfile
cargo fmt --all
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
cargo run --locked -p rewire-probe
```

Open `joy.cpl` and inspect the virtual controller, then issue a manual `a`, `left`, `right` or `trigger` command in the probe. Each returns to neutral after a second. Enter `quit`. Do not use the probe during a game. Resolve any failure before running the mapper.

## Play

```powershell
cargo run --release --locked -p rewire-runtime
```

A separate `%LOCALAPPDATA%\RewireNative\profiles.json` is created on first launch; existing Python config is never changed. Focus your Remote Play window and press F10. Alt+Tab neutralizes output; return to the bound window to resume or press F10 again to disarm. Press Enter in the mapper console to stop. If cursor confinement causes trouble, Ctrl+Alt+Del then Esc is the Windows emergency escape; stop the mapper.

Default generic bindings: WASD left stick, mouse right stick, left/right mouse buttons RT/LT, X/Z RT/LT, Space A, E B, R X, F Y, Q/G shoulders, Shift/C stick clicks, Esc/Tab Menu/View, arrow keys D-pad. All are editable, not game actions. No vehicle/walking switches. Mouse calibration defaults are provisional.

## Desktop (optional)

```powershell
cd desktop
npm install
npm run native:dev
```

Create, duplicate, rename and select profiles; edit bindings and mouse parameters. Stop the session before changes, save, start, and re-arm. The GUI does not process mouse motion. For local executable builds, from rust/ use `./scripts/build-native.ps1` or `./scripts/build-native.ps1 -Desktop`. No installer or driver changes.

Synthetic compute benchmark: `cargo run --release --locked -p rewire-core --example aim_benchmark`. It is not a hardware latency benchmark.

First build must generate the real Cargo/npm lockfiles and format Rust source. Commit those results before enforcing reproducible builds. See [architecture](../docs/rust/architecture.md), [dependency decisions](../docs/rust/dependencies.md), [migration plan](../docs/rust/migration-plan.md), and [verification ledger](../docs/rust/verification.md). No compile, CI pass or gameplay result has been established yet.
