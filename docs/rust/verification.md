# Verification ledger

Python reference commit: 4e384e7982191d5dcfb0954c394b82f7e5083073. Rust branch: feature/rust-rewrite.

| Milestone | Implementation status | Actual verification |
|---|---|---|
| Portable controller/activation | Implemented | Source reviewed; tests not run |
| Native Xbox probe | Implemented | API docs reviewed; Windows test pending |
| Raw Input and focus | Implemented | Win32 docs reviewed; native compile and hook test pending |
| Universal mapper and headless runtime | Implemented | Fake-output and focus tests authored; not run |
| Persistent user profiles | Implemented | Round-trip and invalid-file tests authored; not run |
| Mouse translation | Candidate implemented | Small-motion/reversal tests and synthetic benchmark authored; no benchmark or game results |
| Desktop | Prototype implemented | Tauri/Vue source; dependency resolution, typecheck and build pending |
| Additional controller support | Evaluated/deferred | Xbox-only is intentional; DS4 and physical forwarding are not needed now |
| Personal executable build | Build script and CI configured | No built or tested artifact yet |

Author environment has no Rust compiler, Rust formatter, registry access or Windows hardware. Cargo and npm lockfiles must be resolved by an actual toolchain. CI currently bootstraps lockfile resolution and records formatting as a non-blocking bootstrap check; after formatting and committing the resolved lockfiles, remove the bootstrap and enforce locked builds and formatting. Do not claim green CI without results.

## Required local sequence

1. Close Python Rewire. Build the Rust workspace with the Windows MSVC toolchain. Run cargo fmt, Clippy and tests. Record dependency versions and commit generated lockfile and formatting changes.
2. Run the hardware probe outside the game; check joy.cpl, axes, triggers, button release and unplug. If it fails, stop here and fix compatibility, rather than guessing at the driver.
3. Run the headless mapper. Verify F10, Alt+Tab, focus return, target close/recreation, held keys, rapid press/release, stop and cursor release. Check unmapped inputs and OS shortcuts. Check driver-disconnect behavior without disrupting unrelated devices.
4. Test GTA VI story mode using a manually selected profile. Calibrate sensitivity and deadzone on the real mouse. Compare identical mouse traces and report rates. 
5. Build desktop and verify profile create/rename/duplicate/delete/select, validation, persistence after restart, safe stop before profile changes, and clean desktop exit. Confirm both executables are not run concurrently.

## Known limitations

- Low-level hooks may be silently removed by Windows; the runtime detects reported failures, not every silent hook removal. F10 polling is independent. The capture worker uses per-message Raw Input; buffered capture is a candidate if measurement warrants it.
- HWND/PID validation detects a destroyed window or changed owner on observation, not every same-process HWND reuse race.
- Source-level queue overflow handling is not a measured latency guarantee. Short edges are submitted locally, but the game can sample less often and miss them.
- Mouse translator currently consumes counts per report interval. If mouse polling is slower than report frequency, no-count ticks can produce neutral gaps. Tune or replace based on measurements; current defaults are provisional, not a GTA calibration.
- Event-to-report measurements begin at native callback/message receipt and cover changed reports only. They exclude hardware, driver-to-host, network, console and display latency. No actual latency or CPU improvement has been established.
- No migration of Python layouts, mouse wheel binding, physical-controller forwarding, DS4 output or automatic detection. Legacy migration is optional, not required for a new clean profile.
- UI only changes saved profiles while stopped. No hot profile switching. No public release/signing work.

No claim of working Rust Remote Play functionality is made at this stage.
