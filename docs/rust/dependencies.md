# Dependency decisions

Personal use only; do not add dependencies for hypothetical commercial release requirements. Keep original MIT attribution. The following choices are based on documented APIs, not verified builds.

| Dependency | Reason it is needed | Evidence / trade-off |
|---|---|---|
| HIDMaestro 2.4.1 official SDK | Maintained Xbox 360 virtual controller backend | Explicit UMDF2; isolated .NET 10 helper, documented SDK, [driver ADR](driver-decision.md). Hardware verification pending. |
| windows-sys 0.61.2, selected Win32 features | Official Windows ABI definitions, Raw Input, foreground and input suppression | [Microsoft Raw Input](https://learn.microsoft.com/en-us/windows/win32/inputdev/using-raw-input), [hook constraints](https://learn.microsoft.com/en-us/windows/win32/winmsg/lowlevelkeyboardproc), [message-only windows](https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features). Do not hand-write FFI structures. Winit's [raw input code](https://docs.rs/winit/latest/src/winit/platform_impl/windows/raw_input.rs.html) also demonstrates a typed RAWINPUT buffer; winit is not necessary for the headless worker. |
| serde, serde_json | Versioned settings and typed UI boundary | Standard Rust serialization; don't hand-write a JSON parser or duplicate runtime settings. |
| tempfile | Same-directory temporary-file creation and atomic replacement | [NamedTempFile::persist](https://docs.rs/tempfile/latest/tempfile/struct.NamedTempFile.html). Flush file before replacement. Not a guarantee against every power-loss scenario. |
| Tauri 2 and Vue 3 | Optional unprivileged local profile editor | [IPC](https://v2.tauri.app/concept/inter-process-communication/), [state](https://v2.tauri.app/develop/state-management/), [icons](https://v2.tauri.app/develop/icons/). The headless workspace never depends on Tauri or Node. |
| TypeScript 6.0, Vite 8.4, vue-tsc 3.3 | Frontend build and type checking | Development/build-only; no JavaScript in the native input path. |

Deferred: DS4 is not needed for the current Xbox setup; use a separate adapter if a PlayStation console becomes relevant. Physical controller merging/HidHide, screen capture, image recognition, ML, game-specific detection, macros, commercial installer/signing, network services and telemetry are excluded. Criterion, proptest, tracing and extra async runtimes are not required for the first prototype. Standard tests, channels, time measurements and error reporting suffice.

Do not equate a dependency's documented API with successful integration. Resolve and commit real Cargo/npm lockfiles, then compile and test on the supported Windows machine.

Toolchain policy: current verified Rust release pinned, standard file lock (Rust 1.89 minimum), Node 26 LTS, Vue 3.5.46+, Vite 8.4+, compatible Vue plugin and Vue TSC ranges. TypeScript 6.0.x is a compatibility choice for Vue tooling, not an assertion that the latest TypeScript major works. Dependabot proposes updates; resolve and test them before merging. SDK version is explicit, not fetched dynamically. No lockfile is invented. GitHub Actions formatting remains a bootstrap warning until real formatter output is committed.
