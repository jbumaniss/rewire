# Rewire Rust prototype

Experimental native rewrite. The Python application is still the runnable reference. This workspace currently has no Windows input or driver implementation and no desktop UI. The target is a universal controller mapper with multiple named editable profiles with one explicitly selected active profile, not a game-specific utility. No vehicle detection, screen capture or automatic layout switching.

From this directory:

```powershell
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
```

See [architecture](../docs/rust/architecture.md), [migration plan](../docs/rust/migration-plan.md) and [verification ledger](../docs/rust/verification.md).

Next milestone: a headless Windows Xbox virtual-controller probe.
