//! Typed agent operations using the existing runtime and persistent settings.
use crate::runtime_control::RuntimeControl;
use crate::settings_store::SettingsStore;
use rewire_runtime::settings_io;
use serde_json::{Value, json};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

pub(crate) fn execute(store: &SettingsStore, runtime: &Mutex<RuntimeControl>, request: Value) -> Result<Value, String> {
    let name = request.get("method").and_then(Value::as_str).ok_or("Missing method")?;
    let args = request.get("arguments").cloned().unwrap_or_else(|| json!({}));
    match name {
        "get_settings" => {
            let (settings, revision) = store.read()?;
            Ok(json!({"path":store.path(),"revision":revision,"settings":settings}))
        }
        "get_status" => {
            let status = runtime.lock().unwrap_or_else(|e| e.into_inner()).snapshot();
            serde_json::to_value(status).map_err(|e| e.to_string())
        }
        "export_settings" => {
            let (settings, _) = store.read()?;
            let path = settings_io::export(store.path(), &settings)?;
            Ok(json!({"path":path}))
        }
        "patch_aim" => {
            let patch = args.get("patch").cloned().ok_or("Missing patch")?;
            let phase = runtime.lock().unwrap_or_else(|e| e.into_inner()).snapshot().phase;
            if matches!(phase.as_str(), "Starting" | "Stopping") {
                return Err("Mapper is transitioning; retry when ready".into());
            }
            let (aim, revision, request) = store.patch_aim(patch, |aim| {
                let mapper = runtime.lock().unwrap_or_else(|e| e.into_inner());
                if matches!(mapper.snapshot().phase.as_str(), "Active" | "Disarmed") {
                    Some(mapper.set_aim(aim))
                } else {
                    None
                }
            })?;
            let Some(request) = request else {
                return Ok(json!({"saved":true,"applied":false,"revision":revision,"aim":aim,"message":"Will apply on next connection or retry when ready"}));
            };
            if let Err(error) = request {
                return Ok(json!({"saved":true,"applied":false,"revision":revision,"aim":aim,"error":error}));
            }
            let status = wait_for(runtime, |s| s.applied_aim == Some(aim));
            Ok(json!({"saved":true,"applied":status.applied_aim == Some(aim),"revision":revision,"aim":aim,"phase":status.phase}))
        }
        "set_enabled" => {
            let enabled = args.get("enabled").and_then(Value::as_bool).ok_or("Missing enabled boolean")?;
            {
                let mut mapper = runtime.lock().unwrap_or_else(|e| e.into_inner());
                if !matches!(mapper.snapshot().phase.as_str(), "Active" | "Disarmed") {
                    return Err("Connect the mapper in the desktop first".into());
                }
                mapper.set_enabled(enabled)?;
            }
            let expected = if enabled { "Active" } else { "Disarmed" };
            let status = wait_for(runtime, |s| s.phase == expected);
            Ok(json!({"applied":status.phase == expected,"phase":status.phase,"error":status.error}))
        }
        _ => Err("Unknown agent command".into()),
    }
}

fn wait_for(runtime: &Mutex<RuntimeControl>, done: impl Fn(&rewire_runtime::session::Snapshot) -> bool) -> rewire_runtime::session::Snapshot {
    let deadline = Instant::now() + Duration::from_secs(2);
    loop {
        let status = runtime.lock().unwrap_or_else(|e| e.into_inner()).snapshot();
        if done(&status) || matches!(status.phase.as_str(), "Stopped" | "Failed") || Instant::now() >= deadline {
            return status;
        }
        thread::sleep(Duration::from_millis(15));
    }
}
