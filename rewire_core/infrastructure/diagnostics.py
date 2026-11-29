"""Periodic local diagnostic logging on its own worker."""
import logging
import threading
import time
from pathlib import Path


class TimingReporter:
    def __init__(self, metrics, path, interval=5.0):
        self.metrics = metrics
        self.path = Path(path)
        self.interval = interval
        self.stopping = threading.Event()
        self.worker = threading.Thread(target=self._run, name="rewire-metrics", daemon=True)

    def start(self):
        self.worker.start()

    def stop(self):
        self.stopping.set()
        if self.worker.is_alive():
            self.worker.join(timeout=1)

    def _run(self):
        last = time.perf_counter()
        while not self.stopping.wait(self.interval):
            now = time.perf_counter()
            elapsed, last = now - last, now
            snapshot = self.metrics.snapshot()
            if not snapshot.events:
                continue
            try:
                with self.path.open("a", encoding="utf-8") as stream:
                    stream.write(f"{time.strftime('%H:%M:%S')} mouse {snapshot.events / elapsed:.0f}/s  "
                                 f"sent {snapshot.reports / elapsed:.0f}/s  "
                                 f"worst wait {snapshot.worst_wait_ms:.1f} ms  "
                                 f"worst gap {snapshot.worst_gap_ms:.1f} ms\n")
            except OSError:
                logging.getLogger(__name__).exception("Unable to write timing log")
