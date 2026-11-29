import threading
import unittest
from unittest.mock import Mock

from rewire_core.application.input_capture import CaptureSession


class FakeBackend:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.released = threading.Event()
        self.interrupted = threading.Event()

    def run(self, ready, stopping):
        try:
            if self.fail:
                raise OSError("registration failed")
            ready()
            self.interrupted.wait(2)
            if not stopping.is_set():
                raise OSError("capture lost")
        finally:
            self.released.set()

    def interrupt(self):
        self.interrupted.set()


class CaptureSessionTests(unittest.TestCase):
    def test_waits_for_ready_and_joins_on_shutdown(self):
        backend = FakeBackend()
        failure = Mock()
        session = CaptureSession(backend, failure)
        try:
            session.start()
            self.assertFalse(backend.released.is_set())
        finally:
            session.stop()
        self.assertTrue(backend.released.is_set())
        failure.assert_not_called()

    def test_startup_error_is_reported(self):
        backend = FakeBackend(fail=True)
        failure = Mock()
        session = CaptureSession(backend, failure)
        try:
            with self.assertRaisesRegex(RuntimeError, "initialization failed"):
                session.start()
        finally:
            session.stop()
        self.assertTrue(backend.released.is_set())
        failure.assert_called_once()

    def test_unexpected_capture_loss_notifies_engine(self):
        backend = FakeBackend()
        notified = threading.Event()
        session = CaptureSession(backend, lambda exc: notified.set())
        try:
            session.start()
            backend.interrupt()
            self.assertTrue(notified.wait(1))
        finally:
            session.stop()

    def test_stop_before_start_is_safe(self):
        session = CaptureSession(FakeBackend(), Mock())
        session.stop()
