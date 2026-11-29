# Desktop session milestone

The Vue desktop is unprivileged. Opening the desktop connects the native runtime through Windows UAC in standby, without capturing input. Focus Remote Play and press the configured global function key to bind the first window, or use the ON switch and select the window. The desktop itself is excluded from binding. Selection times out after 20 seconds. The hotkey and manual switch share activation state; OFF retains the window identity, and the next ON re-arms that same window even if another app is focused. Focus loss suspends capture. Disconnect stops the runtime, releases the controller and disables the global hotkey; Connect restores standby. To change targets, disconnect and reconnect.

The runtime and desktop use a versioned, bounded, loopback-only request/reply link with a fresh random token per launch. Closing the link or failing its read timeout stops the session. Commands are limited to status, on, off and stop. The frontend never receives elevated capabilities, and no executable names or arbitrary paths are accepted by the endpoint. UAC requires consent from the same Windows account used to edit settings. The current development build executes from the trusted local checkout; a distributed build must protect the elevated executables from modification by unprivileged users. The token is not a security boundary against other processes already running as that user.

The runtime and SDK bridge must be beside each other. The desktop development build resolves the Rust release output; the combined release build copies both beside the desktop executable. Driver installation remains explicit.

## Acceptance tests (Windows)

- Build native workspace, run Clippy and tests, build desktop frontend and native host.
- Open unelevated desktop; UAC requests permission to connect in standby.
- Deny UAC: error, no controller, no input capture.
- Accept UAC: status changes to standby; focus Remote Play and press F10, status becomes active.
- Alt+Tab: status suspended, neutral output; refocus resumes. Hotkey disables and enables the same selected window from other apps, including the desktop; no unrelated window is captured.
- Toggle OFF from desktop: capture disarmed; keyboard and mouse returned. Disconnect releases virtual controller.
- Close desktop during capture: link closes, runtime releases hooks and controller.
- Invalid settings are rejected and reported. Bindings and calibration persist across restarts.
- Live controller display reflects acknowledged output snapshots (not physical latency measurement).

Live mouse calibration while connected and reliable cursor hiding/restoration are still separate milestones. The profile is immutable for the current session, so edit after disconnecting. No claims of Windows runtime verification until the above tests actually pass.
