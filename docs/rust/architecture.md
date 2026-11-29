# Rewire native rewrite — architecture

Status: Rust headless mapper and desktop prototype implemented, not compiled or verified. Python reference: commit `4e384e7982191d5dcfb0954c394b82f7e5083073`. The verification ledger is authoritative.

## Scope

Personal, non-commercial Windows x64 application; private use is the primary goal. GTA VI is the first gameplay acceptance case, not a runtime dependency. No public distribution or commercial release process is required. Xbox Remote Play is the initial compatibility gate; DualShock 4 remains a future backend only if needed. A controller mapper cannot exceed the game's own camera turn-rate limit or eliminate network/display latency. No custom kernel driver, automatic gameplay actions, cloud service, or mandatory Python runtime. Preserve the original license and attribution.

The product is a universal keyboard/mouse-to-controller mapper, not a GTA-specific utility. Support multiple named, persistent, user-editable profiles from the first settings implementation. Exactly one profile is active at any time, selected explicitly by the user. A physical input maps to the same controller control regardless of gameplay context. The game interprets that controller control. No car/walking layouts, automatic mode switching, screenshots, image recognition, AI classification, or game-specific behaviour are in scope. Profiles are data, not game-specific code. A profile may be named after a game, but the runtime never recognizes or inspects the game to change behavior.

## Components

```mermaid
flowchart TD
    UI["Vue + TypeScript"] <-->|"Tauri commands and snapshots"| APP["Application facade"]
    APP --> CORE["Portable runtime core"]
    WIN["Windows input and focus adapter"] --> CORE
    APP --> STORE["Saved profiles"]
    STORE -->|Explicit selection| PROFILE["Active profile snapshot"]
    PROFILE --> CORE
    CORE --> AIM["Calibrated mouse translation"]
    CORE --> STATE["Controller report"]
    STATE --> PORT["Controller output port"]
    PORT --> XB["ViGEm Xbox adapter"]
    XB --> BUS["External ViGEmBus driver"]
    BUS --> RP["Remote Play"]
    CORE --> SNAP["Runtime snapshot"]
    SNAP --> APP
```

```mermaid
sequenceDiagram
    participant K as Keyboard/mouse
    participant W as Native input worker
    participant R as Runtime worker
    participant V as Virtual controller
    participant U as Desktop UI
    K->>W: Timestamped input
    W->>R: Ordered edges / relative counts
    R->>R: Focus check, mapping, translation
    R->>V: Controller report
    R-->>U: Throttled state snapshot
    Note over W,R: Queue overflow or focus loss invalidates input generation
    R->>V: Neutral report
    Note over U,V: UI never sends high-rate input events
```

## Workspace

- `rust/crates/rewire-core`: portable domain types, state machines, profiles, mapper, translation and deterministic tests.
- `rewire-platform-windows`: native event loop, Windows raw input, foreground and cursor lifecycle, controller backend.
- `rewire-runtime`: orchestration, configuration repository, metrics, bounded queues and shutdown.
- `rust/desktop`: isolated Tauri/Vue workspace, profile editor and start/stop commands. No platform types in UI DTOs.
- `rewire-probe`: headless hardware and latency validation CLI.

Only create additional crates when their functionality is implemented. No empty abstraction layers. The portable crate must not depend on Tauri, Win32, a hardware driver or an async runtime.

## Decisions

1. Rust stable, Cargo workspace, edition 2024. Windows MSVC x64 release target. Keep lockfile under version control.
2. Prefer official `windows` / `windows-sys` bindings to hand-written FFI. Use Raw Input for relative mouse counts and low-level hooks only when suppression is required. Hook callbacks must not do disk I/O, UI work or block on a contended runtime lock. Buffered reads are a benchmark candidate, not an unverified requirement. See [Microsoft Raw Input](https://learn.microsoft.com/en-us/windows/win32/inputdev/using-raw-input) and [hook timeout](https://learn.microsoft.com/en-us/windows/win32/winmsg/lowlevelkeyboardproc).
3. First probe uses `vigem-rust = 0.2.1` with only its x360 feature. Compared documented APIs with MIT-licensed `vigem-client 0.1.4`: both can create X360 and DS4 targets; vigem-rust documents bounded readiness, explicit unplug, typed errors and a readiness type state. Keep the owning Client alive. MIT/Apache-2.0 license. Its smaller project history is a risk, so keep this choice provisional until Windows verification. No rumble or notification workers yet. Rust minimum 1.88 follows the dependency requirement. [vigem-rust](https://docs.rs/vigem-rust/), [vigem-client](https://docs.rs/vigem-client/). ViGEmBus retirement remains an external risk. No new driver.
4. Prefer Tauri 2 + Vue 3 + TypeScript after headless validation. [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) require Windows build tools and WebView2. WebView is optional for the core; benchmark resident memory before choosing final GUI.
5. Serde/serde_json for versioned profile encoding, tempfile for atomic replacement, standard synchronization and test/benchmark primitives. Do not add tracing, Criterion or proptest until a concrete requirement justifies them.
6. Do not include window capture or game-state detection. Neither is necessary to translate physical inputs into controller reports. No screen-capture dependencies or automatic layout changes.
7. Preserve physical-controller forwarding as a later opt-in feature. No HidHide global changes until ownership/rollback has been proved.

## Profile model

```mermaid
flowchart LR
    UI["Profile manager"] --> R["Profile repository"]
    R --> P1["Named profile A"]
    R --> P2["Named profile B"]
    R --> P3["Named profile C"]
    UI -->|Select profile ID| A["Application service"]
    R --> A
    A -->|Validated immutable snapshot| M["Generic mapper"]
    M --> O["Controller report"]
```

A profile has a stable ID, user-defined name, keyboard/mouse bindings and mouse translation settings (horizontal/vertical sensitivity, deadzone compensation, curve, smoothing and inversion as supported by the translator). A generic default is supplied as editable data. Create, rename, duplicate, edit, delete and explicitly select profiles. Never require a specific game name or executable. Profile selection and binding changes are permitted only after the session has stopped and attempted neutralization/unplug. Starting again creates a fresh session that must be armed explicitly. No hot profile switching. A held key must not become a new action until released and pressed again. Keep the settings schema versioned and save atomically. Import legacy Python layouts individually if supported; do not overwrite the Python configuration.

## Runtime invariants

- A hotkey binds a specific HWND/PID; another foreground window cannot activate it.
- Input ownership survives focus changes, but active controller input is cleared on deactivation.
- Ordered button edges must not be silently lost; overflow or worker failure disarms and neutralizes rather than replaying stale input.
- No platform pointer or native handle crosses the portable boundary except opaque numeric window identity. Target window destruction must invalidate activation.
- Floating-point normalized controller reports are encoded only at the platform edge.
- The output worker exclusively owns its controller; shutdown and restart require acknowledged release. External driver failure may prevent a neutral report, so failure is surfaced and target disposal attempted.
- Native callbacks and UI never wait on logging or persistence.
- Mapping rules use controller controls rather than game actions. Keyboard movement maps to left-stick directions; mouse relative movement maps to the right stick; users can bind keyboard and mouse buttons to triggers and other controller buttons. No game constants in the scheduler.
- Keep generic adjustable mouse translation (sensitivity, deadzone compensation and axis inversion), without automatically selecting gameplay-dependent tuning. Each profile owns its bindings and mouse translation settings; global settings own the activation shortcut, controller backend and selected profile ID.
- No input capture until startup completes. No global input suppression while disarmed beyond ownership of already captured press/release pairs.
- All unsafe Windows calls belong to documented platform adapter blocks. Driver or thread lifetime is tested on Windows, not inferred from Rust ownership.

## Verification

Portable unit tests run on Linux and Windows. Windows hardware smoke tests and manual Remote Play checks are separately recorded. Performance claims require before/after evidence on the same PC and mouse, including polling rate, DPI, controller-report timing, lost edges, CPU, and in-game camera response. Rust changes neither the console's camera model nor streaming latency.

See [dependency decisions](dependencies.md) and the [verification ledger](verification.md). The desktop is not required for headless gameplay. The report scheduler submits changed reports only, with immediate button-edge submission; mouse counts are processed at configurable report intervals. This is a candidate design to be measured, not a real-time guarantee.
