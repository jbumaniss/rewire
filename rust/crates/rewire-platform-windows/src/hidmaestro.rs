//! Managed SDK process adapter. No retired ViGEm libraries or private driver ABI.
use crate::lease::SessionLease;
use crate::report_wire::{PROTOCOL, encode};
use rewire_core::controller::{ControllerOutput, ControllerReport};
use std::io::{self, BufRead, BufReader, Write};
use std::os::windows::process::CommandExt;
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Arc;
use std::sync::mpsc::{self, Receiver};
use std::thread;
use std::time::Duration;

const BRIDGE_NAME: &str = "vgt-hidmaestro.exe";
const START_TIMEOUT: Duration = Duration::from_secs(60);
const REPORT_TIMEOUT: Duration = Duration::from_millis(100);
const CLOSE_TIMEOUT: Duration = Duration::from_secs(10);
const CREATE_NO_WINDOW: u32 = 0x08000000;

struct Bridge {
    child: Child,
    input: Option<ChildStdin>,
    replies: Receiver<io::Result<String>>,
}

impl Bridge {
    fn start(path: PathBuf) -> io::Result<Self> {
        if !path.is_file() {
            return Err(io::Error::new(
                io::ErrorKind::NotFound,
                format!(
                    "Missing {}. Build the official HIDMaestro bridge first.",
                    path.display()
                ),
            ));
        }
        let mut child = Command::new(path)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .creation_flags(CREATE_NO_WINDOW)
            .spawn()?;
        let input = child.stdin.take().expect("requested piped stdin");
        let output = child.stdout.take().expect("requested piped stdout");
        let (tx, replies) = mpsc::sync_channel(1);
        if let Err(error) = thread::Builder::new()
            .name("vgt-bridge-replies".into())
            .spawn(move || {
                for reply in BufReader::new(output).lines() {
                    if tx.send(reply).is_err() {
                        break;
                    }
                }
            })
        {
            let _ = child.kill();
            let _ = child.wait();
            return Err(error);
        }
        let mut bridge = Self {
            child,
            input: Some(input),
            replies,
        };
        if let Err(error) = bridge.expect_reply(&format!("{PROTOCOL} ready"), START_TIMEOUT) {
            bridge.terminate();
            return Err(error);
        }
        Ok(bridge)
    }

    fn expect_reply(&mut self, expected: &str, timeout: Duration) -> io::Result<()> {
        let result = match self.replies.recv_timeout(timeout) {
            Ok(Ok(reply)) if reply == expected => Ok(()),
            Ok(Ok(reply)) => Err(io::Error::other(format!("HIDMaestro bridge: {reply}"))),
            Ok(Err(error)) => Err(error),
            Err(error) => Err(io::Error::other(format!(
                "HIDMaestro bridge response failed: {error}"
            ))),
        };
        if result.is_err() {
            self.terminate();
        }
        result
    }

    fn command(&mut self, message: &str, reply: &str, timeout: Duration) -> io::Result<()> {
        // Exactly one small request is outstanding. No unbounded command queue.
        let input = self
            .input
            .as_mut()
            .ok_or_else(|| io::Error::other("Bridge closed"))?;
        let result = writeln!(input, "{message}").and_then(|()| input.flush());
        if let Err(error) = result {
            self.terminate();
            return Err(error);
        }
        self.expect_reply(reply, timeout)
    }

    fn terminate(&mut self) {
        self.input.take();
        if !matches!(self.child.try_wait(), Ok(Some(_))) {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }

    fn close(mut self) -> io::Result<()> {
        let result = self.command("quit", "closed", CLOSE_TIMEOUT);
        self.input.take();
        // The bridge acknowledges after disposing the device. Its final
        // process exit is not on the gameplay path.
        self.terminate();
        result
    }
}

impl Drop for Bridge {
    fn drop(&mut self) {
        // On unexpected unwind close stdin first, so the helper can neutralize.
        self.input.take();
        let deadline = std::time::Instant::now() + CLOSE_TIMEOUT;
        while std::time::Instant::now() < deadline {
            if matches!(self.child.try_wait(), Ok(Some(_))) {
                return;
            }
            thread::sleep(Duration::from_millis(10));
        }
        self.terminate();
    }
}

pub struct XboxOutput {
    bridge: Bridge,
    lease: Arc<SessionLease>,
}

impl XboxOutput {
    pub fn connect() -> io::Result<Self> {
        // Only the explicitly built sibling executable is executed. Never PATH.
        let path = std::env::current_exe()?.with_file_name(BRIDGE_NAME);
        let lease = Arc::new(SessionLease::acquire()?);
        let mut output = Self {
            bridge: Bridge::start(path)?,
            lease,
        };
        output.neutralize()?;
        Ok(output)
    }

    /// Keep the exclusive session lease alive for a capture worker, even if shutdown times out.
    pub fn capture_lease(&self) -> impl Send + 'static {
        Arc::clone(&self.lease)
    }

    pub fn close(mut self) -> io::Result<()> {
        let neutral = self.neutralize();
        let close = self.bridge.close();
        neutral.and(close)
    }
}

impl ControllerOutput for XboxOutput {
    type Error = io::Error;

    fn send(&mut self, report: ControllerReport) -> io::Result<()> {
        self.bridge.command(&encode(report), "ok", REPORT_TIMEOUT)
    }
}
