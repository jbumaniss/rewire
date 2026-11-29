"""Bounded local input-to-report metrics; no disk writes in the input path."""
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True, slots=True)
class TimingSnapshot:
    events: int
    reports: int
    worst_wait_ms: float
    worst_gap_ms: float


class TimingMetrics:
    def __init__(self):
        self._lock = Lock()
        self._pending = None
        self._events = self._reports = 0
        self._wait = self._gap = 0.0

    def input(self, now):
        with self._lock:
            self._events += 1
            if self._pending is None:
                self._pending = now

    def take_pending(self):
        with self._lock:
            pending, self._pending = self._pending, None
            return pending

    def report(self, now, pending, gap):
        with self._lock:
            self._reports += 1
            self._gap = max(self._gap, gap)
            if pending is not None:
                self._wait = max(self._wait, now - pending)

    def reset_pending(self):
        with self._lock:
            self._pending = None

    def snapshot(self):
        with self._lock:
            result = TimingSnapshot(self._events, self._reports, self._wait * 1000, self._gap * 1000)
            self._events = self._reports = 0
            self._wait = self._gap = 0.0
            return result
