# Verification ledger

Baseline: Python commit 4e384e7982191d5dcfb0954c394b82f7e5083073.

| Gate | Status | Evidence |
|---|---|---|
| Branch created | Done | feature/rust-rewrite |
| Portable Rust foundation | Implemented, unverified | Unit tests in rewire-core; CI workflow configured |
| Cargo fmt / Clippy / test | Pending | Rust toolchain unavailable in author environment |
| Native Xbox probe | Implemented, unverified | vigem-rust 0.2.1 x360 only; three encoding tests; no Windows hardware test yet |
| Cargo lockfile | Regeneration required | No cargo/network in author environment; CI bootstraps and uploads resolved lockfile; commit generated file before release-quality locked checks |
| Raw Input and focus | Pending | No native adapter yet |
| Performance comparison | Pending | No measurements |
| Tauri/Vue UI and installer | Planned | Not scaffolded |

Scope decision: multiple named persistent profiles, one explicitly selected active mapping, no screen capture, game detection or automatic mode switching. This is a requirements and architecture change only; no Rust runtime code was changed.

No claim of working Rust Remote Play functionality is made at this stage.
