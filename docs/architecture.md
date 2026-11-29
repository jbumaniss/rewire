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
