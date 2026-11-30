# Verification ledger

Python reference commit: 4e384e7982191d5dcfb0954c394b82f7e5083073. Rust branch: feature/rust-rewrite.

| Milestone | Implementation status | Actual verification |
|---|---|---|
| Portable controller/activation | Implemented | Source reviewed; tests not run |
| Native Xbox probe | Implemented | HIDMaestro SDK source reviewed; .NET bridge compilation and Windows test pending |
| Raw Input and focus | Implemented | Win32 docs reviewed; native compile and hook test pending |
| Universal mapper and headless runtime | Implemented | Fake-output and focus tests authored; not run |
| Persistent user profiles | Implemented | Round-trip and invalid-file tests authored; not run |
| Mouse translation | Candidate implemented | Timestamped sample window; small-motion/reversal/rate-mismatch tests and synthetic benchmark authored; none run |
| Desktop | Prototype implemented | Unprivileged editor only; dependency resolution, typecheck and build pending |
| Additional controller support | Evaluated/deferred | Xbox-only is intentional; DS4 and physical forwarding are not needed now |
| Personal executable build | Build script and CI configured | No built or tested artifact yet |

Author environment has no Rust compiler, Rust formatter, registry access or Windows hardware. Cargo and npm lockfiles must be resolved by an actual toolchain. CI currently bootstraps lockfile resolution and records formatting as a non-blocking bootstrap check; after formatting and committing the resolved lockfiles, remove the bootstrap and enforce locked builds and formatting. Do not claim green CI without results.

## Global activation revision (pending Windows verification)

Window binding, focus suspension and selection were removed from the runtime and desktop. The previous focus-related acceptance criteria are superseded: F10 must toggle in any normal foreground application, Alt+Tab must not suspend translation, and OFF must clear controller output and release cursor confinement. Cursor hiding is implemented in a subsequent revision with an independent recovery process; Windows verification is pending. Verify normal F10 OFF, disconnect, desktop close, capture failure, forced termination of runtime only, recovery-process failure, and preservation of a custom Windows cursor theme. A custom application-drawn pointer may remain visible. Monitor-edge parking additionally keeps the native cursor away from gameplay. Test single and multiple monitors, including negative coordinates, F10 OFF restoring the original position, and no unintended right-stick movement from cursor parking. Rebuild both runtime and desktop because the IPC protocol is now version 2. No Windows verification of this revision has been performed.

## Mouse responsiveness revision (pending verification)

The scheduler retains its target cadence after minor delays and skips missed ticks after a stall. The responsive preset is opt-in: 6× base speed, 1 ms smoothing, 16 ms motion window, 1.25× LT gain. Existing profile values remain unchanged; old profiles deserialize with neutral LT gain. Compare 250 and 500 Hz with identical mouse DPI, in-game sensitivity and motion, using local worst event-to-report diagnostics. No measured latency improvement is claimed yet.

## Follow-up responsiveness revision (pending verification)

Original Python Rewire requested a 1 ms multimedia timer period, used a 16 ms input window, 6 ms default smoothing and 0.34 anti-deadzone. Rust now requests the same timer period for the active runtime session and releases it on shutdown. This is a request, not a guaranteed scheduler precision (especially on Windows 11). The revised opt-in responsive preset uses 16× speed, 1.5× LT gain, 0.10 anti-deadzone, 0.80 curve, zero smoothing and 10 ms input window. A latency-only preset preserves gain, curve and deadzone. Test 10 ms versus 16 ms at 500 Hz with identical physical mouse DPI and in-game sensitivity; try 8 ms only if slow movements remain continuous. Existing saved profiles are not migrated or rewritten automatically. Record local diagnostics and subjective motion tail, and compare with original Rewire. No hardware latency result is claimed.

## Response curves and connected calibration (pending Windows verification)

Existing profiles retain the legacy power response and neutral precision/fast-turn gains. New curves interpolate three monotonic control points at 25%, 50% and 75% normalized velocity after gain, with endpoints fixed at zero and one. Precision and fast-turn gains blend smoothly between 20% and 75% base normalized velocity. The counter measures full-deflection output ticks, not actual game camera speed. Rebuild runtime and Tauri together for IPC protocol version 3. Test legacy profile loading, all presets, monotonic point editing, small movement, diagonal saturation, held LT, rapid reversal and idle neutral. In standby edit calibration, apply without reconnecting, confirm the applied snapshot matches the saved draft, then enable and verify changed behavior. Check invalid settings rejection and that live calibration does not change button ownership. No Windows compilation or gameplay results claimed for this revision.

## Direction-preserving mouse estimator (pending Windows verification)

Both mouse axes now share a timestamped vector history, expiry and smoothing lifecycle. Strongly opposed motion (angle greater than 120 degrees against the accumulated vector) clears both coordinates together; minor single-axis corrections do not erase any history. Curves, gain, anti-deadzone, saturation, inversion and saved calibration are unchanged. Added tests for minor corrections, paired expiry, neutral release, reversal, rotated equivalents and diagonal angle preservation with active curves and LT gain. Validate straight horizontal, vertical and diagonal strokes and target-to-target transitions with the exact same calibration and game settings as the prior build. A game's camera response can still introduce directional distortion; no measured gameplay improvement is claimed.

## Published GTA VI Xbox calibration (pending Windows verification)

Tetik upstream commit bcb421030e63f5ad7c81b534085dc0ba6fecfeb3 (MIT), src/mouse.js, src/mapper.js and src/config.js, is the source of the separate measured look/ADS tables, normalized velocity inversion, per-axis maximum-rate corrections, bounded residual-count accumulator, and default settings. See docs/licenses/tetik-MIT.txt. No new bespoke curve. VGT uses actual native scheduler elapsed time and converts the browser Y convention to controller Y-up. LT selects the on-foot ADS table; vehicle-specific mode is not implemented. Existing profiles default to generic and their values are preserved.

Required in-game GTA VI Xbox Series X settings: Look sensitivity horizontal 7 / vertical 3; Aim sensitivity horizontal 3 / vertical 7; Look acceleration 7; Aim acceleration 1; Standard aim response; right stick deadzone 4. Upstream defaults: sensitivity 14, ADS multiplier 0.6, Y ratio 1, smoothing 10 ms, carry 40 ms. Do not reuse these tables with different game settings. Vertical maxima are upstream estimates from horizontal measurements at matching sensitivity, not directly measured. ADS table represents steady-state pistol aim, not a model of its initial acceleration.

Test the published curve points, distance consistency under unsaturated motion, axis corrections, bounded carry, stale reset, generic isolation, F10, and connected calibration. Compare identical mouse distances at different speeds in-game and verify long turns and ADS transitions. No Windows or Xbox measurements were performed here.

## User-file exchange and native diagnostics (pending Windows verification)

The canonical settings location remains %LOCALAPPDATA%/VirtualGamepadTranslator/profiles.json. Export writes uniquely named full JSON backups in exports; import parses and validates before replacing settings and exports the previous configuration. Disconnect before import or reload. Native diagnostics aggregate input queue age, non-idle motion packet spacing, active tick spacing, translation computation, changed-report SDK round trip and motion-to-changed-report timing. Histograms use upper bounds 0.25, 0.5, 1, 2, 4, 8, 16, 32 and 64 ms plus overflow. The aggregate counters retain no raw history; the separate local rotating mouse trace described below is available for diagnostics. No external telemetry is sent. These counters cannot measure Remote Play or game rendering. Test malformed import, repeated exports, settings reload, and timing counters during F10 activation and shutdown.

## Local MCP diagnostic workflow (pending Windows integration verification)

See [local-agent.md](local-agent.md). The local agent uses a separate stdio server, a per-desktop file mailbox, typed operations and a revision-aware settings store. Native scheduler traces raw motion and output vectors asynchronously using a bounded rotating writer. Test MCP discovery, request/reply, partial patch validation, UI revision synchronization, trace rotation and dropped trace counters. No changes to the mapper math. 

## Required local sequence

1. Close Python Rewire. Build the Rust workspace with the Windows MSVC toolchain. Run cargo fmt, Clippy and tests. Record dependency versions and commit generated lockfile and formatting changes.
2. Build the official SDK bridge and explicitly install its driver after reviewing upstream instructions. Run the hardware probe outside the game; check joy.cpl, axes, triggers, button release and unplug. If it fails, stop here and fix compatibility, rather than guessing at the driver.
3. Run the headless mapper. Verify F10 across applications, Alt+Tab without suspension, held keys, rapid press/release, stop and cursor release. Check unmapped inputs and OS shortcuts. Check driver-disconnect behavior without disrupting unrelated devices.
4. Test GTA VI story mode using a manually selected profile. Calibrate sensitivity and deadzone on the real mouse. Compare identical mouse traces and report rates. 
5. Build desktop and verify profile create/rename/duplicate/delete/select, validation, persistence after restart, saved-profile snapshot behavior and clean desktop exit. Confirm both executables are not run concurrently.

## Known limitations

- Low-level hooks may be silently removed by Windows; the runtime detects reported failures, not every silent hook removal. F10 uses the low-level keyboard hook; silent hook removal can also affect the shortcut. The capture worker uses per-message Raw Input; buffered capture is a candidate if measurement warrants it.
- Source-level queue overflow handling is not a measured latency guarantee. Short edges are submitted locally, but the game can sample less often and miss them.
- Mouse translator retains timestamped movement over a configurable window, with bounded idle release. Defaults are provisional; movement retention adds a latency trade-off. Synthetic rate tests are unrun.
- Event-to-report measurements begin at native callback/message receipt and cover changed reports only. They exclude hardware, driver-to-host, network, console and display latency. No actual latency or CPU improvement has been established.
- No migration of Python layouts, mouse wheel binding, physical-controller forwarding, DS4 output or automatic detection. Legacy migration is optional, not required for a new clean profile.
- Editor only changes persisted profiles; active sessions retain their snapshot. No hot profile switching. No public release/signing work.

No claim of working Rust Remote Play functionality is made at this stage.

Additional verification gates: compile .NET 10 helper against official 2.4.1 SDK; verify SDK payload and driver deployment; measure IPC/acknowledgment latency at target rates; check backend cleanup on EOF, error and timeout; test exclusive file lease across native processes and bounded capture shutdown. Forced termination may leave SDK cleanup pending. Desktop start/stop and live preview deferred until privilege separation is verified. Silent Windows hook removal remains unresolved. No driver was installed by this source change.
