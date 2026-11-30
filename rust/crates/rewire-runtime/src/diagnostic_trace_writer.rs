//! Bounded asynchronous JSONL trace; no filesystem I/O on the report worker.
use crate::settings_io;
use rewire_core::aim::AimSettings;
use serde::Serialize;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{self, SyncSender, RecvTimeoutError};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

const QUEUE_CAPACITY: usize = 8192;
const FILE_LIMIT: u64 = 16 * 1024 * 1024;
const FLUSH_INTERVAL: Duration = Duration::from_millis(250);

#[derive(Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub(crate) enum TraceRecord {
    Start { report_hz: u16, aim: AimSettings },
    Activation { at_us: u64, active: bool },
    Calibration { at_us: u64, aim: AimSettings },
    Motion { at_us: u64, dx: i32, dy: i32, queue_us: u64 },
    Tick { at_us: u64, right: [f32; 2], lt: f32, translation_us: u64, submission_us: u64, changed: bool },
}

pub(crate) struct DiagnosticTraceWriter {
    sender: Option<SyncSender<TraceRecord>>,
    worker: Option<JoinHandle<()>>,
}

impl DiagnosticTraceWriter {
    pub(crate) fn start() -> Result<Self, String> {
        let path = settings_io::default_path().map_err(|e| e.to_string())?;
        let directory = path.parent().ok_or("Missing data directory")?.join("diagnostics");
        fs::create_dir_all(&directory).map_err(|e| e.to_string())?;
        let writer = RotatingTrace::new(directory).map_err(|e| e.to_string())?;
        let (sender, receiver) = mpsc::sync_channel(QUEUE_CAPACITY);
        let worker = thread::Builder::new().name("vgt-diagnostic-trace".into()).spawn(move || {
            let mut writer = writer;
            let mut last_flush = Instant::now();
            loop {
                match receiver.recv_timeout(FLUSH_INTERVAL) {
                    Ok(record) => {
                        if writer.append(&record).is_err() { break; }
                    }
                    Err(RecvTimeoutError::Timeout) => {}
                    Err(RecvTimeoutError::Disconnected) => break,
                }
                if last_flush.elapsed() >= FLUSH_INTERVAL {
                    if writer.file.flush().is_err() { break; }
                    last_flush = Instant::now();
                }
            }
            let _ = writer.file.flush();
        }).map_err(|e| e.to_string())?;
        Ok(Self { sender: Some(sender), worker: Some(worker) })
    }

    /// Drop trace records under pressure instead of delaying controller output.
    pub(crate) fn record(&self, record: TraceRecord) -> bool {
        self.sender.as_ref().is_some_and(|sender| sender.try_send(record).is_ok())
    }
}

impl Drop for DiagnosticTraceWriter {
    fn drop(&mut self) {
        self.sender.take();
        if let Some(worker) = self.worker.take() {
            // Detach on a stalled disk; normal shutdown flushes the queued trace.
            let deadline = Instant::now() + Duration::from_secs(1);
            while !worker.is_finished() && Instant::now() < deadline {
                thread::sleep(Duration::from_millis(5));
            }
            if worker.is_finished() { let _ = worker.join(); }
        }
    }
}

struct RotatingTrace {
    directory: PathBuf,
    file: BufWriter<File>,
    bytes: u64,
}

impl RotatingTrace {
    fn new(directory: PathBuf) -> io::Result<Self> {
        Self::rotate(&directory)?;
        let file = BufWriter::new(File::create(directory.join("trace.jsonl"))?);
        Ok(Self { directory, file, bytes: 0 })
    }

    fn rotate(directory: &Path) -> io::Result<()> {
        let current = directory.join("trace.jsonl");
        let previous = directory.join("trace.previous.jsonl");
        if current.exists() {
            match fs::remove_file(&previous) {
                Ok(()) => {}
                Err(e) if e.kind() == io::ErrorKind::NotFound => {}
                Err(e) => return Err(e),
            }
            fs::rename(current, previous)?;
        }
        Ok(())
    }

    fn append(&mut self, record: &TraceRecord) -> io::Result<()> {
        let mut bytes = serde_json::to_vec(record).map_err(io::Error::other)?;
        bytes.push(b'\n');
        if self.bytes + bytes.len() as u64 > FILE_LIMIT {
            self.file.flush()?;
            // Close the current file before renaming it on Windows.
            let next = BufWriter::new(File::create(self.directory.join("trace.next"))?);
            drop(std::mem::replace(&mut self.file, next));
            Self::rotate(&self.directory)?;
            self.file = BufWriter::new(File::create(self.directory.join("trace.jsonl"))?);
            let _ = fs::remove_file(self.directory.join("trace.next"));
            self.bytes = 0;
        }
        self.file.write_all(&bytes)?;
        self.bytes += bytes.len() as u64;
        Ok(())
    }
}

pub(crate) fn micros(duration: Duration) -> u64 {
    duration.as_micros().min(u128::from(u64::MAX)) as u64
}
