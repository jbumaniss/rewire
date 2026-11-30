# Virtual Gamepad Translator — native prototype

Generic Windows x64 keyboard/mouse-to-Xbox mapping. HIDMaestro 2.4.1 official SDK; Rust owns all input processing. No retired ViGEm dependency in the native runtime. No game logic.

## Build prerequisites

- Windows x64, Rust MSVC toolchain (pinned in rust-toolchain.toml), Microsoft C++ Build Tools / Windows SDK.
- .NET 10 SDK and the official HIDMaestro 2.4.1 SDK DLL with UMDF2 payload. Obtain from [the upstream project](https://github.com/hifihedgehog/HIDMaestro/releases); do not use a legacy community wrapper.
- Optional unprivileged profile editor: Node 26, WebView2 and [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

From this directory, generate genuine lockfiles and check source before running anything:

```powershell
cargo generate-lockfile
cargo fmt --all
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
.\scripts\build-native.ps1 -SdkDll 'C:\path\to\official\HIDMaestro.Core.dll'
```

Build does not install drivers. Inspect upstream requirements before driver setup. The SDK uses UMDF2 and may manage its own driver packages/certificate. No test-signing or security-policy bypass is required or recommended. Close the Python mapper first, leave its existing driver installed.

## First hardware check

In an explicitly elevated PowerShell (not the desktop WebView), from rust/:

```powershell
.\target\release\vgt-hidmaestro.exe --install-driver
.\target\release\rewire-probe.exe
```

Driver install is explicit. SDK may still manage updates during creation. Check joy.cpl and XInput: enter a, left, right, trigger and quit. Check signs, release and unplug. Stop if any gate fails.

## Headless mapper

```powershell
.\target\release\rewire-runtime.exe
```

Settings: `%LOCALAPPDATA%\VirtualGamepadTranslator\profiles.json`. F10 toggles global translation independently of foreground focus; disable translation before using the desktop normally. Enter in the console to stop. Existing Python settings are untouched. Only one native session per Windows user; stop before restarting. The generic profile maps physical controls to Xbox controls, not game actions. Mouse window and sensitivity defaults are provisional.

## Profile editor (optional)

```powershell
cd desktop
npm install
npm run native:dev
```

Run without administrator privileges. The desktop connects the elevated runtime in standby and displays its status and controller reports. Use the global shortcut or manual switch to enable translation. Disconnect before editing profiles; reconnect to apply changes. Rebuild both the runtime and desktop together (IPC protocol version 2). No extra driver or UI dependencies are introduced into the Rust translator.

See [verification ledger](../docs/rust/verification.md), [dependency decisions](../docs/rust/dependencies.md) and [driver decision](../docs/rust/driver-decision.md). Build, driver behavior and gameplay remain unverified. Commit generated Cargo/npm lockfiles and formatter output after actual resolution.
