# Rewire architecture and Xbox foundation

`rewire.pyw` is the stable launcher. The `rewire_core` package separates application composition, settings, mappings, Windows APIs, input hooks, controller lifecycle, aim processing, runtime coordination and Tkinter presentation.

## Activation

Focus the streaming game window and press F10 (or the configured toggle key). Rewire binds to its window handle and owning process ID, rather than a process-name allowlist. Switching away releases input; returning to exactly the same window resumes it. Press F10 again to disarm. If a streaming window is recreated, disarm and bind the new window. The legacy targets setting is retained for the optional upstream image detector.

## Controller lifecycle

Keyboard/mouse is the default. HidHide is not enabled automatically. Xbox physical-controller forwarding is intentionally disabled until reliable exclusion of Rewire's own X360 virtual device is implemented; the existing PlayStation forwarding is opt-in with `"physical_controller": true` in config.json. PlayStation users can additionally opt into HidHide using `"hide_physical_controller": true`. Run the existing unhide.bat if an earlier installation left cloaking on.

## Verification

Run with Python 3.12:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m compileall -q rewire_core rewire.pyw
```

On Windows, verify that joy.cpl lists the virtual controller, Xbox Remote Play accepts the configured hotkey, WASD and mouse work, Alt+Tab releases input, and returning to the bound window resumes it. Check that closing the app releases its virtual controller.

The mouse conversion algorithm and existing gameplay layouts have not been tuned in this foundation change.

## Controller output boundary

The engine publishes one immutable `ControllerState` through the `ControllerOutput` protocol. Axes use normalized floats (positive Y is up); trigger normalization is shared. The composition root constructs the platform adapter, which owns the virtual controller and the report encoding. Xbox and PlayStation have separate adapters. The UI reads the same state snapshot as the report, including active-button indicators. Unit tests use fake gamepads without ViGEmBus or Windows.

```mermaid
flowchart LR
    E[Engine] --> S[ControllerState]
    E --> O[ControllerOutput protocol]
    O --> X[XboxOutput]
    O --> P[PlayStationOutput]
    X --> V[vgamepad / ViGEmBus]
    P --> V
    S --> U[UI snapshot]
```

The existing mouse algorithm and gameplay mode behavior remain unchanged.

## Settings boundary

`domain/settings.py` owns validated immutable settings and layouts. The composition root loads a snapshot through the JSON repository; the UI creates a replacement snapshot, saves through the repository interface, and applies it under the engine lock. The engine never writes the configuration file or shares mutable layout dictionaries with the UI. Existing version-2 files remain supported; corrupt JSON is backed up, and future schema versions are rejected without overwriting them. The old ramp override is now calibration-only and is not persisted as an active setting. The experimental AI detector remains dormant until its dedicated refactoring step.

Explicit saved layouts are retained, including empty layouts and intentionally unbound keys; the default V ability is added only when constructing default layouts. Invalid fields recover independently, without replacing valid settings.

## Input capture lifecycle

The composition root starts a `CaptureSession` and waits for successful registration before starting controller output. The Windows backend owns the message window, raw input registration and both hooks, and removes them in reverse order even after partial initialization. Startup errors are shown to the user; unexpected capture failure disables activation. The engine retains hotkey polling independently of the hooks. A platform-independent `InputState` distinguishes captured physical presses from active controller inputs, so focus loss clears game input without letting a held key restart until released. UI reads an immutable held-input snapshot. Raw mouse decoding uses the ABI header size and rejects invalid or absolute reports.

A press originally passed to Windows also retains its ownership until release. Activating Rewire while a key is held must not steal the repeat or key-up from Windows.

## Vehicle detection

One optional NumPy detector and shared Windows capture adapter replace the two root scripts. Detection runs in a worker; observations are scoped to window and activation generation. Missing frames fall back to manual mode switching. No automatic screenshot saving. Set `"vehicle_detection": false` to disable capture. The old OpenCLIP experiment is now offline-only at `python -m tools.experimental_detect image.png` (optional torch/open_clip_torch/Pillow dependencies). No AI model is loaded in the desktop runtime.

## Diagnostics and experimental tooling

The production runtime no longer polls puppet.json or runs first-person/calibration macros. Passive timing metrics are collected in memory; a dedicated reporter writes timing.log outside the hot path. Worst wait is the oldest unreported local mouse event to report completion, not network or display latency. Run `python -m tools.benchmark_aim` for a synthetic calculation benchmark without Windows drivers. No automated game input is needed.

## Quality gates

CI runs Python 3.12 on Windows and Linux: Ruff correctness rules, compilation, unit tests, a Windows import smoke check, and a synthetic aim benchmark. Driver installation is not part of CI. The runtime requirement files separate the virtual controller, optional NumPy detection and optional pygame physical controller forwarding. Tested direct dependency versions are pinned; this is not a complete transitive lockfile. The optional OpenCLIP experiment is isolated from runtime installation.

## Precision mouse engine

Mouse counts are accumulated in an O(1)-amortized rolling window, filtered as velocity, scaled per axis for look or mapped on-foot aim, then passed through a radial deadzone/curve. Output stays normalized float until the controller adapter. Defaults: 16 ms window, 6 ms smoothing, look multipliers 1.0, aim multipliers 1.5, full-scale reference 12000 counts/s (twice the old reference, increasing headroom at existing high sensitivity). No 8-bit intermediate, movement gate, replay debt or experimental ramp boost. Existing sensitivity, curve, and starting push values migrate; the feel intentionally changes. Advanced aim settings expose the new controls. Game-side camera acceleration and streaming latency cannot be removed by the mapper.

## Presentation components

The desktop shell delegates to a keyboard canvas, controller preview, slider widgets, console picker, advanced aim dialog and per-console presentation profile. UI labels no longer mutate shared domain mappings. Controller rendering uses immutable controller reports, and keyboard rendering uses settings and held-key snapshots.

## Windows distribution

The development launcher remains `rewire.pyw` and keeps its existing repository-local config.json. The PyInstaller one-folder build stores settings and logs under `%LOCALAPPDATA%\\Rewire`. The build explicitly collects vgamepad binaries, runs a driver-independent import/DLL smoke test, and uploads the unsigned x64 folder as a CI artifact. Build locally with `powershell -ExecutionPolicy Bypass -File scripts/build-windows.ps1`. ViGEmBus remains an external system prerequisite. The distribution must be tested with the real driver and Remote Play before release; code signing and third-party redistribution/license review remain release tasks.

Final integration hardening: aim validation bounds are shared with the advanced editor, exact count cancellation neutralizes the filter, blank capture frames fall back to manual mode switching, and the composition root explicitly neutralizes/releases the virtual controller before restarting. The Windows monitor APIs now have pointer-safe signatures.
