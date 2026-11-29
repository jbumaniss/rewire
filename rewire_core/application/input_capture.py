"""Lifecycle contract for capture workers; independent of Windows."""
from collections.abc import Callable
from threading import Event, Thread
from typing import Protocol


class InputSink(Protocol):
    def on_key(self, vk: int, down: bool, alt: bool) -> bool: ...
    def on_mouse(self, name: str, down: bool) -> bool: ...
    def on_raw(self, dx: int, dy: int) -> None: ...


class CaptureBackend(Protocol):
    def run(self, ready: Callable[[], None], stopping: Event) -> None: ...
    def interrupt(self) -> None: ...


class CaptureSession:
    def __init__(self, backend: CaptureBackend, on_failure: Callable[[Exception], None]):
        self._backend = backend
        self._on_failure = on_failure
        self._ready = Event()
        self._stopping = Event()
        self._error: Exception | None = None
        self._thread = Thread(target=self._run, name="rewire-input", daemon=True)
        self._started = False

    def _run(self):
        try:
            self._backend.run(self._ready.set, self._stopping)
            if not self._stopping.is_set():
                raise RuntimeError("Input capture stopped unexpectedly")
        except Exception as exc:
            self._error = exc
            if not self._stopping.is_set():
                self._on_failure(exc)
        finally:
            self._ready.set()

    def start(self, timeout: float = 5.0):
        if self._started:
            raise RuntimeError("Capture session cannot be started twice")
        self._started = True
        self._thread.start()
        if not self._ready.wait(timeout):
            self.stop(timeout)
            raise TimeoutError("Input capture did not initialize")
        if self._error is not None:
            raise RuntimeError("Input capture initialization failed") from self._error
        if not self._thread.is_alive():
            raise RuntimeError("Input capture is not running")

    def stop(self, timeout: float = 2.0):
        self._stopping.set()
        if self._started and self._thread.is_alive():
            self._backend.interrupt()
            self._thread.join(timeout)
            if self._thread.is_alive():
                raise TimeoutError("Input capture did not stop")
