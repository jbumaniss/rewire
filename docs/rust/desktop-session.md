# Desktop session milestone

The Vue desktop is unprivileged. Opening it connects the native runtime through Windows UAC in standby, without capturing input. The configured global function key and manual ON/OFF switch control the same activation state. Translation remains active across ordinary foreground changes, including Alt+Tab. There is no target selection, focus requirement or remembered window. Disconnect stops the runtime, releases the controller and disables the shortcut; Connect restores standby. F10 is the default return to normal input. Protected Windows desktops are outside the capture scope.

The runtime and desktop use a versioned, bounded, loopback-only request/reply link with a fresh random token per launch. Closing the link or failing its read timeout stops the session. Commands are limited to status, on, off and stop. The frontend never receives elevated capabilities, and no executable names or arbitrary paths are accepted by the endpoint. UAC requires consent from the same Windows account used to edit settings. The current development build executes from the trusted local checkout; a distributed build must protect the elevated executables from modification by unprivileged users. The token is not a security boundary against other processes already running as that user.

The runtime and SDK bridge must be beside each other. The desktop development build resolves the Rust release output; the combined release build copies both beside the desktop executable. Driver installation remains explicit.

## Acceptance tests (Windows)

- Build native workspace, run Clippy and tests, build desktop frontend and native host.
- Open unelevated desktop; UAC requests permission to connect in standby.
- Deny UAC: error, no controller, no input capture.
- Accept UAC: status changes to standby; press F10 in any ordinary application, status becomes active.
- Alt+Tab: translation remains active; no target selection or suspension. Press F10 from another application to disable, verify neutral output, and press again to re-enable.
- Toggle OFF from desktop: capture disarmed; keyboard and mouse returned. Disconnect releases virtual controller.
- Close desktop during capture: link closes, runtime releases hooks and controller.
- Invalid settings are rejected and reported. Bindings and calibration persist across restarts.
- Live controller display reflects acknowledged output snapshots (not physical latency measurement).

Cursor confinement parks the pointer at the exposed bottom or right edge of an actual monitor, independent of foreground focus. On normal OFF or shutdown the original pointer position is restored. The fallback reduces the visible portion of a cursor whose hotspot is at its top-left; it cannot guarantee invisibility of arbitrary application-drawn cursors. The separate cursor recovery process temporarily replaces the documented standard Windows cursor shapes and restores the current theme on OFF, shutdown, or parent pipe EOF. The saved Windows cursor scheme is not modified. The runtime also attempts restoration if the recovery process fails. Custom application-rendered cursors are outside this mechanism; simultaneous forced termination of both processes may require manual cursor-theme reload. After stopping both processes, run `target\\release\\rewire-runtime.exe --restore-cursor` from the rust directory if necessary. Rebuild both native runtime and desktop for IPC protocol version 2. The responsive mouse preset and optional LT gain are persisted per profile; disconnect before editing. The latency-only preset shortens the motion window and disables smoothing without changing gain or deadzone. Sliders use explicit linear increments. Live mouse calibration remains a separate milestone. The profile is immutable for the current session, so edit after disconnecting. No claims of Windows runtime verification until the above tests actually pass.
