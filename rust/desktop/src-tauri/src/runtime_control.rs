//! The WebView stays unelevated. Only the fixed native mapper is launched with
//! UAC consent, and only a bounded session-control protocol crosses the link.
use rewire_core::aim::AimSettings;
use rewire_runtime::{desktop_link::{PROTOCOL, read_message}, session::Snapshot};
use std::io::{self, BufReader, Write};
use std::net::{Ipv4Addr, TcpListener, TcpStream};
use std::path::PathBuf;
use std::sync::{Arc, Mutex, mpsc};
use std::thread;
use std::time::{Duration, Instant};

const POLL: Duration = Duration::from_millis(25);
const IO_TIMEOUT: Duration = Duration::from_secs(3);
const CONNECT_TIMEOUT: Duration = Duration::from_secs(120);

enum Request {
    SetEnabled(bool),
    SetAim(AimSettings),
    Stop,
}

pub struct RuntimeControl {
    shared: Arc<Mutex<Snapshot>>,
    requests: Option<mpsc::SyncSender<Request>>,
}

impl Default for RuntimeControl {
    fn default() -> Self {
        Self { shared: Arc::new(Mutex::new(Snapshot::default())), requests: None }
    }
}

impl RuntimeControl {
    pub fn snapshot(&self) -> Snapshot {
        self.shared.lock().unwrap_or_else(|e| e.into_inner()).clone()
    }

    pub fn set_enabled(&mut self, enabled: bool) -> Result<(), String> {
        if matches!(self.snapshot().phase.as_str(), "Stopped" | "Failed") {
            return if enabled { self.connect(true) } else { Ok(()) };
        }
        self.send(Request::SetEnabled(enabled))
    }

    pub fn set_aim(&self, aim: AimSettings) -> Result<(), String> {
        if !aim.valid() {
            return Err("Invalid mouse calibration".into());
        }
        if !matches!(self.snapshot().phase.as_str(), "Disarmed" | "Active") {
            return Err("Mapper is not ready for calibration".into());
        }
        self.send(Request::SetAim(aim))
    }

    pub fn connect(&mut self, enable_when_ready: bool) -> Result<(), String> {
        if matches!(self.snapshot().phase.as_str(), "Stopped" | "Failed") {
            let path = runtime_path()?;
            let (tx, rx) = mpsc::sync_channel(8);
            let shared = self.shared.clone();
            *shared.lock().unwrap_or_else(|e| e.into_inner()) = Snapshot {
                phase: "Starting".into(), ..Snapshot::default()
            };
            let worker_shared = shared.clone();
            if let Err(error) = thread::Builder::new().name("vgt-desktop-link".into()).spawn(move || {
                if let Err(error) = run(path, rx, &worker_shared, enable_when_ready) {
                    *worker_shared.lock().unwrap_or_else(|e| e.into_inner()) = Snapshot {
                        phase: "Failed".into(), error: Some(error), ..Snapshot::default()
                    };
                }
            }) {
                *shared.lock().unwrap_or_else(|e| e.into_inner()) = Snapshot::default();
                return Err(error.to_string());
            }
            self.requests = Some(tx);
        }
        Ok(())
    }

    pub fn stop(&self) -> Result<(), String> {
        if matches!(self.snapshot().phase.as_str(), "Stopped" | "Failed") {
            return Ok(());
        }
        self.send(Request::Stop)
    }

    fn send(&self, request: Request) -> Result<(), String> {
        self.requests.as_ref().ok_or("Mapper is not connected")?
            .try_send(request).map_err(|e| e.to_string())
    }
}

fn runtime_path() -> Result<PathBuf, String> {
    let sibling = std::env::current_exe().map_err(|e| e.to_string())?
        .with_file_name("rewire-runtime.exe");
    let path = if sibling.is_file() {
        sibling
    } else if cfg!(debug_assertions) {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../target/release/rewire-runtime.exe")
    } else {
        sibling
    };
    if !path.is_file() {
        return Err(format!("Native mapper missing: {}. Build the Rust runtime first.", path.display()));
    }
    let path = std::path::absolute(path).map_err(|e| e.to_string())?;
    if !path.with_file_name("vgt-hidmaestro.exe").is_file() {
        return Err("HIDMaestro bridge missing beside the mapper. Build it first.".into());
    }
    Ok(path)
}

fn token() -> Result<String, String> {
    let mut bytes = [0u8; 32];
    getrandom::fill(&mut bytes).map_err(|e| e.to_string())?;
    use std::fmt::Write as _;
    let mut result = String::with_capacity(64);
    for byte in bytes {
        write!(&mut result, "{byte:02x}").expect("formatting a string cannot fail");
    }
    Ok(result)
}

fn elevate(path: &std::path::Path, args: &str) -> Result<(), String> {
    use std::os::windows::ffi::OsStrExt;
    use std::ptr::null;
    use std::ptr::null_mut;
    use windows_sys::Win32::System::Com::{CoInitializeEx, CoUninitialize, COINIT_APARTMENTTHREADED, COINIT_DISABLE_OLE1DDE};
    use windows_sys::Win32::UI::Shell::ShellExecuteW;
    use windows_sys::Win32::UI::WindowsAndMessaging::SW_HIDE;
    let verb: Vec<u16> = "runas".encode_utf16().chain(Some(0)).collect();
    let file: Vec<u16> = path.as_os_str().encode_wide().chain(Some(0)).collect();
    let params: Vec<u16> = args.encode_utf16().chain(Some(0)).collect();
    // SAFETY: this dedicated worker initializes its own COM apartment.
    // All ShellExecute pointers are null or NUL-terminated strings alive for the call.
    let result = unsafe {
        let hr = CoInitializeEx(null(), (COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE) as u32);
        if hr < 0 {
            return Err(format!("COM initialization failed: 0x{:08x}", hr as u32));
        }
        let handle = ShellExecuteW(null_mut(), verb.as_ptr(), file.as_ptr(), params.as_ptr(), null(), SW_HIDE);
        CoUninitialize();
        handle as isize
    };
    if result <= 32 {
        return Err(format!("Could not start the elevated mapper (Windows shell code {result})."));
    }
    Ok(())
}

fn configure(stream: &TcpStream) -> io::Result<()> {
    // Winsock accepted sockets inherit the listener's nonblocking mode.
    // The request/reply protocol uses blocking reads with explicit timeouts.
    stream.set_nonblocking(false)?;
    stream.set_read_timeout(Some(IO_TIMEOUT))?;
    stream.set_write_timeout(Some(IO_TIMEOUT))?;
    stream.set_nodelay(true)
}

fn run(path: PathBuf, requests: mpsc::Receiver<Request>, shared: &Mutex<Snapshot>, mut enable_when_ready: bool) -> Result<(), String> {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).map_err(|e| e.to_string())?;
    let port = listener.local_addr().map_err(|e| e.to_string())?.port();
    listener.set_nonblocking(true).map_err(|e| e.to_string())?;
    let secret = token()?;
    elevate(&path, &format!("--desktop {port} {secret}"))?;
    let deadline = Instant::now() + CONNECT_TIMEOUT;
    let (mut stream, mut reader) = loop {
        match requests.try_recv() {
            Ok(Request::SetEnabled(enabled)) => enable_when_ready = enabled,
            Ok(Request::SetAim(_)) => {}
            Ok(Request::Stop) | Err(mpsc::TryRecvError::Disconnected) => {
                *shared.lock().unwrap_or_else(|e| e.into_inner()) = Snapshot::default();
                return Ok(());
            }
            Err(mpsc::TryRecvError::Empty) => {}
        }
        match listener.accept() {
            Ok((mut stream, _)) => {
                configure(&stream).map_err(|e| e.to_string())?;
                let mut reader = BufReader::new(stream.try_clone().map_err(|e| e.to_string())?);
                let expected = format!("{PROTOCOL} {secret}");
                if read_message(&mut reader, 128).ok().flatten().as_deref() == Some(expected.as_str()) {
                    writeln!(stream, "start").map_err(|e| e.to_string())?;
                    break (stream, reader);
                }
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {}
            Err(error) => return Err(error.to_string()),
        }
        if Instant::now() >= deadline {
            return Err("Elevated mapper did not connect".into());
        }
        thread::sleep(POLL);
    };
    drop(listener);
    let mut ready = false;
    let mut stopping = false;
    loop {
        let mut command = String::from("status");
        match requests.recv_timeout(POLL) {
            Ok(Request::Stop) => {
                stopping = true;
                command = "stop".into();
            }
            Ok(Request::SetEnabled(enabled)) if !stopping => {
                if ready {
                    command = if enabled { "on" } else { "off" }.into();
                    enable_when_ready = false;
                } else { enable_when_ready = enabled; }
            }
            Ok(Request::SetAim(aim)) if ready && !stopping => {
                command = format!("aim {}", serde_json::to_string(&aim).map_err(|e| e.to_string())?);
            }
            Ok(Request::SetEnabled(_) | Request::SetAim(_)) | Err(mpsc::RecvTimeoutError::Timeout) => {}
            Err(mpsc::RecvTimeoutError::Disconnected) => return Ok(()),
        }
        if ready && enable_when_ready && !stopping && command == "status" {
            command = "on".into();
            enable_when_ready = false;
        }
        writeln!(stream, "{command}").map_err(|e| format!("Mapper {command} write: {e}"))?;
        let line = read_message(&mut reader, 8192).map_err(|e| format!("Mapper {command} response: {e}"))?
            .ok_or("Mapper disconnected before reporting its final status")?;
        let status: Snapshot = serde_json::from_str(&line).map_err(|e| e.to_string())?;
        ready = status.phase != "Starting";
        let terminal = matches!(status.phase.as_str(), "Stopped" | "Failed");
        *shared.lock().unwrap_or_else(|e| e.into_inner()) = status;
        if terminal { return Ok(()); }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;

    #[test]
    fn accepted_connection_waits_for_delayed_reply() {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
        let mut peer = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
        listener.set_nonblocking(true).unwrap();
        let (mut stream, _) = listener.accept().unwrap();
        configure(&stream).unwrap();
        let worker = thread::spawn(move || {
            peer.set_read_timeout(Some(IO_TIMEOUT)).unwrap();
            let mut request = [0; 7];
            peer.read_exact(&mut request).unwrap();
            assert_eq!(&request, b"status\n");
            thread::sleep(Duration::from_millis(100));
            peer.write_all(b"ready\n").unwrap();
        });
        stream.write_all(b"status\n").unwrap();
        let mut reader = BufReader::new(stream);
        assert_eq!(read_message(&mut reader, 128).unwrap().as_deref(), Some("ready"));
        worker.join().unwrap();
    }
}
