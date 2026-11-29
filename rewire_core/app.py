"""Application composition and lifecycle."""
import logging
import subprocess
import threading
import sys

from .config import CFG_PATH, HERE, FROZEN, restart_command
from pathlib import Path
from .infrastructure.diagnostics import TimingReporter
from .infrastructure.persistence.json_settings import JsonSettingsRepository
from .controllers import ControllerSession
from .engine import Engine
from .application.input_capture import CaptureSession
from .infrastructure.windows.input import WindowsInputBackend
from .infrastructure.controllers import create_output
from .ui import App
from .presentation.console_picker import ask_console
from .detection.service import DetectionService
from tkinter import messagebox


def main():
    Path(HERE).mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(Path(HERE) / "errors.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", encoding="utf-8")
    repository = JsonSettingsRepository(CFG_PATH)
    settings = repository.load()
    if settings.console is None:
        console = ask_console()
        if console is None:
            return
        settings = settings.with_console(console)
        repository.save(settings)
    try:
        output = create_output(settings.console)
    except Exception as exc:
        logging.getLogger(__name__).exception("Virtual controller initialization failed")
        messagebox.showerror("Rewire controller", f"Cannot create the virtual controller. Check ViGEmBus.\n{exc}")
        return
    eng = Engine(settings, output)
    if not eng.xbox and settings.physical_controller:
        try:
            output.set_rumble_handler(eng.real.set_rumble)
        except Exception:
            logging.getLogger(__name__).exception("Physical-controller rumble unavailable")
    controllers = ControllerSession(eng)
    capture = CaptureSession(WindowsInputBackend(eng), eng.on_capture_failure)
    out = threading.Thread(target=eng.loop, daemon=True)
    detection = None
    desktop = None
    reporter = TimingReporter(eng.metrics, Path(HERE) / "timing.log")
    try:
        controllers.start()
        try:
            capture.start()
        except (RuntimeError, TimeoutError) as exc:
            messagebox.showerror("Rewire input capture", str(exc.__cause__ or exc))
            return
        out.start()
        try:
            from .detection.vehicle_card import detect_vehicle
            from .infrastructure.windows.capture import WindowCapture
            detection = DetectionService(WindowCapture(), detect_vehicle, eng.detection_target,
                                         eng.vehicle_detected, eng.detection_availability)
            detection.start()
        except ImportError:
            logging.getLogger(__name__).info("Optional vehicle detection unavailable")
        reporter.start()
        desktop = App(eng, repository)
        desktop.root.mainloop()
    finally:
        eng.running = False
        eng.wake.set()
        try:
            capture.stop()
        except (OSError, TimeoutError):
            logging.getLogger(__name__).exception("Input capture shutdown failed")
        finally:
            if out.is_alive():
                out.join(timeout=1)
            if detection is not None:
                detection.stop()
            reporter.stop()
            controllers.stop()
    if desktop is not None and desktop.restart_requested:
        # Release virtual controller references before starting the replacement process.
        del desktop, capture, controllers, eng, output, reporter, detection, out
        import gc
        gc.collect()
        subprocess.Popen(restart_command(frozen=FROZEN, executable=sys.executable), cwd=HERE)
