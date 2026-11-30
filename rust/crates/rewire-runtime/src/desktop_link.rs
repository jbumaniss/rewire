//! Elevated runtime endpoint. Only a fixed set of session commands is accepted.
//! No arbitrary paths, executable names, or shell commands cross this boundary.
use crate::{session::{Session, Snapshot}, settings_io};
use std::ffi::OsString;
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpStream};
use std::time::Duration;

pub const PROTOCOL: &str = "VGT-DESKTOP/4";
const COMMAND_LIMIT: u64 = 2048;
const IO_TIMEOUT: Duration = Duration::from_secs(3);

/// Bound local IPC messages and reject unterminated input.
pub fn read_message(reader: &mut impl BufRead, limit: u64) -> io::Result<Option<String>> {
    let mut line = String::new();
    if reader.take(limit).read_line(&mut line)? == 0 {
        return Ok(None);
    }
    if !line.ends_with('\n') {
        return Err(io::Error::new(io::ErrorKind::InvalidData, "Incomplete or oversized IPC message"));
    }
    Ok(Some(line.trim_end_matches(['\r', '\n']).to_owned()))
}

pub fn run(args: impl Iterator<Item = OsString>) -> Result<(), String> {
    let args: Vec<String> = args.map(|arg| arg.into_string().map_err(|_| "Invalid argument".to_owned())).collect::<Result<_, _>>()?;
    let [port, token] = args.as_slice() else {
        return Err("Invalid desktop launch arguments".into());
    };
    let port: u16 = port.parse().map_err(|_| "Invalid desktop port")?;
    if token.len() != 64 || !token.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("Invalid desktop launch identity".into());
    }
    let addr = SocketAddr::from((Ipv4Addr::LOCALHOST, port));
    let mut stream = TcpStream::connect_timeout(&addr, IO_TIMEOUT).map_err(|e| e.to_string())?;
    stream.set_read_timeout(Some(IO_TIMEOUT)).map_err(|e| e.to_string())?;
    stream.set_write_timeout(Some(IO_TIMEOUT)).map_err(|e| e.to_string())?;
    stream.set_nodelay(true).map_err(|e| e.to_string())?;
    let mut reader = BufReader::new(stream.try_clone().map_err(|e| e.to_string())?);
    writeln!(stream, "{PROTOCOL} {token}").map_err(|e| e.to_string())?;
    if read_message(&mut reader, 128).map_err(|e| e.to_string())?.as_deref() != Some("start") {
        return Err("Desktop handshake refused".into());
    }
    let start = (|| {
        let path = settings_io::default_path().map_err(|e| e.to_string())?;
        let settings = settings_io::load(&path)?;
        Session::start(&settings)
    })();
    let mut session = match start {
        Ok(session) => session,
        Err(error) => {
            // Consume the first request before sending its terminal response.
            if read_message(&mut reader, 128).map_err(|e| e.to_string())?.is_some() {
                write_snapshot(&mut stream, &Snapshot {
                    phase: "Failed".into(), error: Some(error.clone()), ..Snapshot::default()
                })?;
            }
            return Err(error);
        }
    };
    while let Some(line) = read_message(&mut reader, COMMAND_LIMIT).map_err(|e| e.to_string())? {
        match line.as_str() {
            "status" => {}
            "on" => session.request_activation(true),
            "off" => session.request_activation(false),
            "stop" => session.request_stop(),
            _ if line.starts_with("aim ") => {
                let aim = serde_json::from_str(&line[4..]).map_err(|e| format!("Invalid calibration command: {e}"))?;
                session.request_aim(aim)?;
            }
            _ => return Err("Unknown desktop command".into()),
        }
        let status = session.snapshot();
        write_snapshot(&mut stream, &status)?;
        if matches!(status.phase.as_str(), "Stopped" | "Failed") {
            break;
        }
    }
    session.join()
}

fn write_snapshot(stream: &mut TcpStream, status: &Snapshot) -> Result<(), String> {
    serde_json::to_writer(&mut *stream, status).map_err(|e| e.to_string())?;
    writeln!(stream).map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn messages_are_bounded_and_leave_the_following_line_intact() {
        let mut input = &b"on\r\noff\n"[..];
        assert_eq!(read_message(&mut input, 8).unwrap().as_deref(), Some("on"));
        assert_eq!(read_message(&mut input, 8).unwrap().as_deref(), Some("off"));
        assert_eq!(read_message(&mut input, 8).unwrap(), None);
        let mut oversized = &b"unbounded command\n"[..];
        assert!(read_message(&mut oversized, 8).is_err());
        let mut truncated = &b"on"[..];
        assert!(read_message(&mut truncated, 8).is_err());
    }
}
