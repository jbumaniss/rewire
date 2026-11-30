//! Local file mailbox; no listener, no extra elevation, no UI-thread polling.
use crate::{agent_command_service, runtime_control::RuntimeControl, settings_store::SettingsStore};
use rewire_runtime::settings_io;
use serde_json::{Value, json};
use std::fs;
use std::io::Read;
use std::path::Path;
use std::sync::{Arc, Mutex, atomic::{AtomicBool, Ordering}};
use std::thread::{self, JoinHandle};
use std::time::Duration;

const REQUEST_LIMIT: u64 = 64 * 1024;

pub(crate) struct AgentBridge {
    stop: Arc<AtomicBool>,
    worker: Option<JoinHandle<()>>,
}

impl AgentBridge {
    pub(crate) fn start(store: Arc<SettingsStore>, runtime: Arc<Mutex<RuntimeControl>>) -> Result<Self, String> {
        let root = store.path().parent().ok_or("Missing settings directory")?.join("agent");
        fs::create_dir_all(&root).map_err(|e| e.to_string())?;
        let mut random = [0u8; 16];
        getrandom::fill(&mut random).map_err(|e| e.to_string())?;
        let session = random.iter().map(|b| format!("{b:02x}")).collect::<Vec<_>>().join("");
        let directory = root.join(session);
        fs::create_dir(&directory).map_err(|e| e.to_string())?;
        let endpoint = root.join("endpoint.json");
        let descriptor = serde_json::to_vec(&json!({"directory":directory,"pid":std::process::id(),"version":1})).map_err(|e| e.to_string())?;
        settings_io::write_atomic(&endpoint, &descriptor)?;
        let stop = Arc::new(AtomicBool::new(false));
        let worker_stop = stop.clone();
        let worker = thread::Builder::new().name("vgt-agent-bridge".into()).spawn(move || {
            while !worker_stop.load(Ordering::Acquire) {
                process_requests(&directory, &store, &runtime, &worker_stop);
                thread::sleep(Duration::from_millis(25));
            }
            // Only remove the descriptor if it still names this desktop session.
            if fs::read(&endpoint).ok().as_deref() == Some(descriptor.as_slice()) {
                let _ = fs::remove_file(endpoint);
            }
            let _ = fs::remove_dir_all(directory);
        }).map_err(|e| e.to_string())?;
        Ok(Self { stop, worker: Some(worker) })
    }
}

impl Drop for AgentBridge {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn process_requests(directory: &Path, store: &SettingsStore, runtime: &Mutex<RuntimeControl>, stop: &AtomicBool) {
    let Ok(entries) = fs::read_dir(directory) else { return; };
    for (path, id) in entries.flatten().filter_map(|entry| {
        let path = entry.path();
        request_id(&path).map(|id| (path, id))
    }).take(64) {
        if stop.load(Ordering::Acquire) { break; }
        let response = directory.join(format!("response-{id}.json"));
        let request = read_request(&path);
        // Remove before executing, preventing accidental replay.
        if fs::remove_file(&path).is_err() { continue; }
        let result = request.and_then(|request| agent_command_service::execute(store, runtime, request));
        let body = match result {
            Ok(value) => json!({"ok":true,"result":value}),
            Err(error) => json!({"ok":false,"error":error}),
        };
        if let Ok(bytes) = serde_json::to_vec(&body) {
            let _ = settings_io::write_atomic(&response, &bytes);
        }
    }
}

fn request_id(path: &Path) -> Option<String> {
    let name = path.file_name()?.to_str()?;
    let id = name.strip_prefix("request-")?.strip_suffix(".json")?;
    (id.len() == 32 && id.bytes().all(|b| b.is_ascii_hexdigit())).then(|| id.to_owned())
}

fn read_request(path: &Path) -> Result<Value, String> {
    let mut bytes = Vec::new();
    fs::File::open(path).map_err(|e| e.to_string())?.take(REQUEST_LIMIT + 1).read_to_end(&mut bytes).map_err(|e| e.to_string())?;
    if bytes.len() as u64 > REQUEST_LIMIT { return Err("Agent request too large".into()); }
    serde_json::from_slice(&bytes).map_err(|e| e.to_string())
}
