//! Independent recovery process. Parent EOF restores the cursor even when the
//! capture runtime is terminated without running its destructors.
use super::system_cursor_visibility::{SystemCursorVisibility, restore_system_cursors};
use std::io::{self, BufRead, BufReader, Write};
use std::os::windows::process::CommandExt;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::mpsc::{self, Receiver};
use std::thread;
use std::time::{Duration, Instant};

pub const CURSOR_GUARD_ARGUMENT: &str = "--cursor-visibility-guard";
const CREATE_NO_WINDOW: u32 = 0x08000000;
const RESPONSE_TIMEOUT: Duration = Duration::from_millis(500);
const START_TIMEOUT: Duration = Duration::from_secs(3);

pub(super) struct CursorGuardProcess {
    child: Child,
    input: Option<ChildStdin>,
    responses: Receiver<String>,
    may_be_hidden: bool,
}

impl CursorGuardProcess {
    pub(super) fn start() -> io::Result<Self> {
        let mut child = Command::new(std::env::current_exe()?)
            .arg(CURSOR_GUARD_ARGUMENT)
            .creation_flags(CREATE_NO_WINDOW)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let input = child.stdin.take().ok_or_else(|| io::Error::other("Missing cursor guard input"))?;
        let output = child.stdout.take().ok_or_else(|| io::Error::other("Missing cursor guard output"))?;
        let (sender, responses) = mpsc::channel();
        thread::Builder::new().name("vgt-cursor-ack".into()).spawn(move || {
            let mut reader = BufReader::new(output);
            let mut line = String::new();
            while let Ok(size) = reader.read_line(&mut line) {
                if size == 0 || sender.send(line.trim_end_matches(['\r', '\n']).to_owned()).is_err() {
                    break;
                }
                line.clear();
            }
        })?;
        let guard = Self { child, input: Some(input), responses, may_be_hidden: false };
        guard.acknowledge(START_TIMEOUT)?;
        Ok(guard)
    }

    fn acknowledge(&self, timeout: Duration) -> io::Result<()> {
        match self.responses.recv_timeout(timeout) {
            Ok(line) if line == "ok" => Ok(()),
            Ok(line) => Err(io::Error::other(format!("Cursor guard: {line}"))),
            Err(error) => Err(io::Error::other(format!("Cursor guard response: {error}"))),
        }
    }

    pub(super) fn set_hidden(&mut self, hidden: bool) -> io::Result<()> {
        if self.child.try_wait()?.is_some() {
            return Err(io::Error::other("Cursor recovery process exited"));
        }
        if self.may_be_hidden == hidden {
            return Ok(());
        }
        // Retain the recovery flag until a restore is acknowledged.
        if hidden {
            self.may_be_hidden = true;
        }
        let input = self.input.as_mut().ok_or_else(|| io::Error::other("Cursor guard closed"))?;
        writeln!(input, "{}", if hidden { "hide" } else { "show" })?;
        input.flush()?;
        self.acknowledge(RESPONSE_TIMEOUT)?;
        self.may_be_hidden = hidden;
        Ok(())
    }
}

impl Drop for CursorGuardProcess {
    fn drop(&mut self) {
        // EOF is also the crash recovery signal in the independent process.
        drop(self.input.take());
        let deadline = Instant::now() + RESPONSE_TIMEOUT;
        let clean_exit = loop {
            match self.child.try_wait() {
                Ok(Some(status)) => break status.success(),
                Ok(None) if Instant::now() < deadline => thread::sleep(Duration::from_millis(10)),
                _ => {
                    if self.child.kill().is_ok() {
                        let _ = self.child.wait();
                    }
                    break false;
                }
            }
        };
        if !clean_exit && self.may_be_hidden {
            // A failed recovery process must not leave standard cursors hidden.
            let _ = restore_system_cursors();
        }
    }
}

/// Internal child entry point. No capture or controller initialization occurs.
pub fn run_cursor_guard() -> io::Result<()> {
    let mut visibility = SystemCursorVisibility::default();
    let mut output = io::stdout().lock();
    writeln!(output, "ok")?;
    output.flush()?;
    for line in io::stdin().lock().lines() {
        let hidden = match line?.as_str() {
            "hide" => true,
            "show" => false,
            _ => return Err(io::Error::other("Invalid cursor guard command")),
        };
        if let Err(error) = visibility.set_hidden(hidden) {
            writeln!(output, "error: {error}")?;
            output.flush()?;
            return Err(error);
        }
        writeln!(output, "ok")?;
        output.flush()?;
    }
    visibility.set_hidden(false)
}

/// Manual recovery after both the runtime and its guard have been stopped.
pub fn restore_cursor_theme() -> io::Result<()> {
    restore_system_cursors()
}
