# Rust migration milestones

Reference branch: feature/modular-xbox-foundation. Do not merge or remove Python until acceptance. Each milestone is a separately reviewable change with passing checks and explicit unresolved risks. Record evidence in verification.md, not just expected results.

| Stage | Deliverable | Acceptance gate |
|---|---|---|
| 0 | Architecture and portable foundation | Cargo fmt, Clippy and tests on Windows/Linux |
| 1 | Native controller probe | Existing ViGEmBus; virtual Xbox 360 visible in joy.cpl/XInput; correct buttons/axes; neutral on exit; no driver install |
| 2 | Native input and focus | Relative counts verified; F10 bind/disarm; focus loss releases; short presses; no swallowed unrelated input; bounded queues |
| 3 | Headless runtime | Fake adapters test lifecycle, mapping, controller failure, overflow, disconnect, focus transitions and shutdown |
| 4 | Settings and profiles | Versioned Serde schema; import existing Python config without changing it; GTA profile externalized; atomic writes |
| 5 | Measured aim | Compare legacy and candidate translators, small motion/reversals/saturation, game deadzone calibration; no invented optimum |
| 6 | Desktop | Tauri + Vue UI, typed IPC, controller preview and profile editor; core independent of webview |
| 7 | Optional features | Capture prototype, detector fixtures; manual switching always available; evaluate DS4 and physical controller forwarding |
| 8 | Packaging and release | CI artifacts, installer, no Python dependency, driver prerequisite documented, clean-machine tests and license review |

## Benchmark protocol

Use the same Windows PC, remote client, controller driver, mouse DPI and polling rate for Python and Rust. Measure median, p95, p99, max event-to-report time, report jitter, CPU, memory and lost transitions at 125/250/500/1000 Hz. Compare equal input traces with the same translation algorithm before comparing new algorithms. Separate local report submission from game response and streaming latency. Synthetic tests cannot certify gameplay feel.

## First hardware gate

Start with a headless Xbox controller probe. No mouse capture or UI in the probe. Use a visible, harmless manual controller input test in joy.cpl, not a gameplay macro. Verify unplug on exit and clean failure when the driver is absent. Compare both candidate Rust libraries using their documented APIs before selecting one. No signing or new driver work.

## Rollback

Use a separate checkout or git worktree for this branch. Keep the Python checkout, config and installed driver intact. Never run both virtual controller applications together during the compatibility check.
