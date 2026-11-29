# Desktop session milestone

The Vue desktop is unprivileged. The ON switch saves the active profile, launches the fixed native runtime through Windows UAC, then requests a five-second window selection after the controller is ready. Focus the intended Remote Play window in that interval or use the configured function key. The application window itself is excluded. After initial connection the same hotkey and manual switch control the same activation state. OFF disarms; Disconnect stops the runtime and releases the controller. Focus loss suspends capture.

The runtime and desktop use a versioned, bounded, loopback-only request/reply link with a fresh random token per launch. Closing the link or failing its read timeout stops the session. Commands are limited to status, on, off and stop. The frontend never receives elevated capabilities, and no executable names or arbitrary paths are accepted by the endpoint. UAC requires consent from the same Windows account used to edit settings. The current development build executes from the trusted local checkout; a distributed build must protect the elevated executables from modification by unprivileged users. The token is not a security boundary against other processes already running as that user.

The runtime and SDK bridge must be beside each other. The desktop development build resolves the Rust release output; the combined release build copies both beside the desktop executable. Driver installation remains explicit.

## Acceptance tests (Windows)

- Build native workspace, run Clippy and tests, build desktop frontend and native host.
- Open unelevated desktop; OFF is shown, ON prompts for UAC.
- Deny UAC: error, no controller, no input capture.
- Accept UAC: status changes to selecting; focus Remote Play, status becomes active.
- Alt+Tab: status suspended, neutral output; refocus resumes. Hotkey disables and enables with selected window.
- Toggle OFF from desktop: capture disarmed; keyboard and mouse returned. Disconnect releases virtual controller.
- Close desktop during capture: link closes, runtime releases hooks and controller.
- Invalid settings are rejected and reported. Bindings and calibration persist across restarts.
- Live controller display reflects acknowledged output snapshots (not physical latency measurement).

Live mouse calibration while connected and reliable cursor hiding/restoration are still separate milestones. The profile is immutable for the current session, so edit after disconnecting. No claims of Windows runtime verification until the above tests actually pass.
