#[cfg(windows)]
fn main() -> std::process::ExitCode {
    if let Err(error) = run() {
        eprintln!("Controller probe failed: {error}");
        return std::process::ExitCode::FAILURE;
    }
    std::process::ExitCode::SUCCESS
}

#[cfg(not(windows))]
fn main() -> std::process::ExitCode {
    eprintln!("This hardware probe requires Windows and the official HIDMaestro bridge.");
    std::process::ExitCode::FAILURE
}

#[cfg(windows)]
fn run() -> Result<(), Box<dyn std::error::Error>> {
    use rewire_core::controller::{Button, ControllerOutput, ControllerReport, Stick, Trigger};
    use rewire_platform_windows::hidmaestro::XboxOutput;
    use std::io::{self, BufRead, Write};
    use std::time::Duration;

    let mut pad = XboxOutput::connect()?;
    println!("Virtual Xbox controller connected. Inspect it in joy.cpl.");
    println!("Commands: a, left, right, trigger, quit. Each test lasts one second.");

    // This CLI does not capture system input or execute game commands.
    // A test is emitted only in response to an explicit console command.
    let result = (|| -> Result<(), Box<dyn std::error::Error>> {
        let stdin = io::stdin();
        let mut lines = stdin.lock().lines();
        loop {
            print!("probe> ");
            io::stdout().flush()?;
            let Some(line) = lines.next() else {
                break;
            };
            let line = line?;
            let mut report = ControllerReport::default();
            match line.trim() {
                "quit" | "q" => break,
                "a" => report.buttons.set(Button::South, true),
                "left" => report.left = Stick::new(1.0, 0.0),
                "right" => report.right = Stick::new(0.0, 1.0),
                "trigger" => report.right_trigger = Trigger::new(1.0),
                _ => {
                    println!("Use a, left, right, trigger or quit.");
                    continue;
                }
            }
            pad.send(report)?;
            std::thread::sleep(Duration::from_secs(1));
            pad.neutralize()?;
        }
        Ok(())
    })();

    let cleanup = pad.close();
    result?;
    cleanup?;
    println!("Controller unplugged.");
    Ok(())
}
