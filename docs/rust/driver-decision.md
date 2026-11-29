# ADR: replace retired ViGEm with HIDMaestro

Decision 2026-11-29: target HIDMaestro 2.4.1 (released Nov 27), official SDK; no ViGEm fallback in native Rust. Original Python branch is unchanged.

- [ViGEm end of life](https://docs.nefarius.at/projects/ViGEm/End-of-Life/): retired.
- [HIDMaestro official documentation](https://hidmaestro.org/), [release information](https://hidmaestro.org/press/), [SDK source at v2.4.1](https://github.com/hifihedgehog/HIDMaestro/tree/v2.4.1/sdk/HIDMaestro.Core): actively developed MIT SDK, Xbox 360/XInput profile, explicit UMDF2 option and device disposal.
- [Native Rust client](https://github.com/janeblower/hidmaestro-client-rust) pins driver 2.0.0. Do not adopt it for the current SDK without explicit compatibility evidence.
- [libvirtualgamepad](https://github.com/Nonary/libvirtualgamepad) is a credible MIT alternative with Xbox Series/One XInput, but not Xbox 360. Its producer packages require downstream signing and Rust would need a native protocol client. [libvirtualhid](https://github.com/LizardByte/libvirtualhid) requires a licensed Windows broker and a C++ integration. [Nefarius VirtualPad](https://docs.nefarius.at/projects/VirtualPad/) is commercial partner software. Do not write a driver.

Use a small .NET 10 helper with the official SDK. All input capture, scheduling, mappings, calibration and profiles remain Rust. A private versioned line protocol with one outstanding report and acknowledgement isolates vendor API and failures. This is not shared-memory driver reverse engineering. The helper is built separately from a manually obtained matching upstream SDK release; no vendored binaries. Driver creation may install/update and locally trust the upstream UMDF2 package. It requires administrator privileges. Use an explicitly elevated headless console for first hardware validation; do not auto-elevate a WebView application. Desktop privilege separation is an outstanding task, not hidden by the adapter.

The response timeout is a failure policy, not a latency measurement. Forced helper termination may leave cleanup for the vendor; verify it on Windows. The Y-axis sign and exact XInput quantization must be measured, not inferred from normalized SDK inputs. No successful compilation or Remote Play compatibility yet.

Manual acceptance: build SDK helper, inspect driver setup prompt/documentation, run joy.cpl probe outside gameplay, verify XInput signs and triggers, short edges, neutralization, process crash cleanup, and compare local event-to-report latency. If it fails, investigate the other maintained alternatives; never silently restore ViGEm.
