"""Application composition and lifecycle."""
import logging
import threading

from .config import CFG_PATH, HERE
from pathlib import Path
from .infrastructure.diagnostics import TimingReporter
from .infrastructure.persistence.json_settings import JsonSettingsRepository
from .controllers import ControllerSession
from .engine import Engine
from .application.input_capture import CaptureSession
from .infrastructure.windows.input import WindowsInputBackend
from .infrastructure.controllers import create_output
from .ui import App, apply_console, ask_console
from .detection.service import DetectionService
from tkinter import messagebox


def main():
    repository = JsonSettingsRepository(CFG_PATH)
    settings = repository.load()
    if settings.console is None:
        console = ask_console()
        if console is None:
            return
        settings = settings.with_console(console)
        repository.save(settings)
    apply_console(settings.console)
    output = create_output(settings.console)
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
        App(eng, repository).root.mainloop()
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
