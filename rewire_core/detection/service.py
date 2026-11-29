"""Vehicle detection runs outside the input/output hot path."""
from collections.abc import Callable
from dataclasses import dataclass
import logging
import threading


@dataclass(frozen=True, slots=True)
class DetectionTarget:
    hwnd: int
    generation: int


class ConsecutiveEvidence:
    def __init__(self, required=2):
        if required < 1:
            raise ValueError("required must be positive")
        self.required = required
        self.target = None
        self.count = 0

    def observe(self, target, detected):
        if target != self.target:
            self.target = target
            self.count = 0
        self.count = self.count + 1 if detected is True else 0
        return target is not None and self.count >= self.required


class DetectionService:
    def __init__(self, capture, detector: Callable, target: Callable, publish: Callable,
                 availability: Callable, interval=0.2):
        self.capture = capture
        self.detector = detector
        self.target = target
        self.publish = publish
        self.availability = availability
        self.interval = interval
        self.stopping = threading.Event()
        self.worker = threading.Thread(target=self._run, name="rewire-detection", daemon=True)

    def start(self):
        self.worker.start()

    def stop(self):
        self.stopping.set()
        if self.worker.is_alive():
            self.worker.join(timeout=1)

    def _run(self):
        evidence = ConsecutiveEvidence()
        try:
            while not self.stopping.wait(self.interval):
                target = self.target()
                if target is None:
                    evidence.observe(None, False)
                    continue
                try:
                    frame = self.capture.grab(target.hwnd)
                    detected = self.detector(frame)
                    if self.target() != target or self.stopping.is_set():
                        evidence.observe(None, False)
                        continue
                    self.availability(target, detected is not None)
                    if evidence.observe(target, detected):
                        self.publish(target)
                except Exception:
                    logging.getLogger(__name__).exception("Vehicle detection failed")
                    self.availability(target, False)
                    evidence.observe(target, False)
        finally:
            target = self.target()
            if target is not None:
                self.availability(target, False)
