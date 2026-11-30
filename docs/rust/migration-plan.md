# Rust migration milestones

Reference branch: feature/modular-xbox-foundation. Do not merge or remove Python until acceptance. Primary goal: play games privately; GTA VI is the initial gameplay case. Each milestone is a separately reviewable change with passing checks and explicit unresolved risks. Record evidence in verification.md, not just expected results.

| Stage | Deliverable | Acceptance gate |
|---|---|---|
| 0 | Architecture and portable foundation | Cargo fmt, Clippy and tests on Windows/Linux |
| 1 | Native controller probe | Official HIDMaestro SDK; explicit driver setup, virtual Xbox 360 visible in joy.cpl/XInput; correct buttons/axes; neutral on exit |
| 2 | Native input and global activation | Relative counts verified; F10 toggles globally; deactivation releases; short presses; no swallowed unrelated input; bounded queues |
| 3 | Headless runtime | Fake adapters test lifecycle, mapping, controller failure, overflow, disconnect, activation transitions and shutdown |
| 4 | Settings and bindings | Versioned Serde schema; multiple named persistent profiles with explicit selection, independent bindings and mouse settings, safe profile transitions; atomic writes; optionally import a user-selected legacy layout without modifying Python config |
| 5 | Measured mouse translation | Compare legacy and candidate translators, small motion/reversals/saturation, adjustable generic sensitivity and deadzone; no invented optimum |
| 6 | Desktop | Tauri + Vue UI, typed settings IPC, unprivileged profile management and binding editor; core independent of webview |
| 7 | Additional controller support | Evaluated: defer DS4 and physical controller forwarding until needed; no screen capture or detection |
| 8 | Packaging and release | Personal Windows build, no Python dependency, driver prerequisite documented; installer optional, no public release workflow |

## Scope and compatibility

One explicitly selected binding profile is active at a time. Users can create and save different profiles for different games or preferences. For example, W can always mean left-stick up, while acceleration uses a separately bound right trigger. These are illustrative bindings, not mandatory keys. Do not carry over automatic mode switching, vehicle detection, mode-dependent macros or special GTA actions. Importing an old on-foot/driving configuration requires an explicit choice of layout rather than guessing. Manual saved profiles are part of stage 4, not an optional later feature. Tests and manual UI verification must cover profile CRUD, independent settings, persistence, invalid selection, stop before profile changes and held keys on restart.

## Benchmark protocol

Use the same Windows PC, remote client, mouse DPI and polling rate for comparisons. Record differing driver backends as a confounding variable. Measure median, p95, p99, max event-to-report time, report jitter, CPU, memory and lost transitions at 125/250/500/1000 Hz. Compare equal input traces with the same translation algorithm before comparing new algorithms. Separate local report submission from game response and streaming latency. Synthetic tests cannot certify gameplay feel.

## First hardware gate

Start with a headless Xbox controller probe. No mouse capture or UI in the probe. Use a visible, harmless manual controller input test in joy.cpl, not a gameplay macro. Verify unplug on exit and clean failure when the driver is absent. Use the official HIDMaestro SDK through the bridge. If the probe fails, investigate maintained alternatives rather than restoring ViGEm. No automatic security configuration changes.

## Rollback

Use a separate checkout or git worktree for this branch. Keep the Python checkout, config and installed driver intact. Never run both virtual controller applications together during the compatibility check.

Implementation status and actual acceptance evidence are tracked in [verification.md](verification.md). The headless mapper is the priority; desktop and local build are available as unverified prototypes, not mandatory for first hardware validation.
