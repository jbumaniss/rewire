#[cfg(windows)]
fn main() -> std::process::ExitCode {
    if let Err(error) = run() {
        eprintln!("{error}");
        return std::process::ExitCode::FAILURE;
    }
    std::process::ExitCode::SUCCESS
}

#[cfg(not(windows))]
fn main() -> std::process::ExitCode {
    eprintln!("The native mapper requires Windows.");
    std::process::ExitCode::FAILURE
}

#[cfg(windows)]
fn run() -> Result<(), String> {
    use rewire_runtime::{session::Session, settings_io};
    use std::path::PathBuf;
    let mut args = std::env::args_os().skip(1).peekable();
    if args.peek().is_some_and(|arg| arg == rewire_platform_windows::capture::CURSOR_GUARD_ARGUMENT) {
        args.next();
        if args.next().is_some() {
            return Err("Invalid cursor guard arguments".into());
        }
        return rewire_platform_windows::capture::run_cursor_guard().map_err(|error| error.to_string());
    }
    if args.peek().is_some_and(|arg| arg == "--restore-cursor") {
        args.next();
        if args.next().is_some() {
            return Err("Invalid cursor recovery arguments".into());
        }
        return rewire_platform_windows::capture::restore_cursor_theme()
            .map_err(|error| error.to_string());
    }
    if args.peek().is_some_and(|arg| arg == "--desktop") {
        args.next();
        return rewire_runtime::desktop_link::run(args);
    }
    let path = match args.next() {
        Some(path) => PathBuf::from(path),
        None => settings_io::default_path().map_err(|e| e.to_string())?,
    };
    if args.next().is_some() {
        return Err("Usage: rewire-runtime [profiles.json]".into());
    }
    let settings = settings_io::load(&path)?;
    if !path.exists() {
        settings_io::save(&path, &settings)?;
    }
    let mut session = Session::start(&settings)?;
    println!("Settings: {}", path.display());
    println!(
        "Profile: {}",
        settings.active().ok_or("Missing profile")?.name
    );
    // Wait until the startup worker reports a result before asking for input.
    while session.snapshot().phase == "Starting" && !session.is_finished() {
        std::thread::sleep(std::time::Duration::from_millis(25));
    }
    if session.is_finished() {
        return session.join();
    }
    println!(
        "Press F{} anywhere on the interactive Windows desktop to toggle translation.",
        settings.hotkey - 0x6f
    );
    println!("Turn translation OFF before using the desktop. Press Enter here to stop.");
    let mut line = String::new();
    std::io::stdin()
        .read_line(&mut line)
        .map_err(|e| e.to_string())?;
    session.join()?;
    let status = session.snapshot();
    println!(
        "Stopped; changed reports: {}; worst measured event-to-report: {:.2} ms",
        status.changed_reports, status.worst_input_to_report_ms
    );
    Ok(())
}
