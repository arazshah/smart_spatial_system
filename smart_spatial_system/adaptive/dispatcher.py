"""Poll persisted work; never confuse HTTP disconnect with computation cancellation."""

import logging
from threading import Event, Thread

logger = logging.getLogger(__name__)


class AdaptiveDispatcher:
    def __init__(self, service, interval=0.1):
        if interval <= 0:
            raise ValueError("interval must be positive")
        self.service = service
        self.interval = interval
        self._stop = Event()
        self._thread = None

    def tick(self):
        states = (
            "queued",
            "profiling",
            "planning",
            "running",
            "evaluating",
            "repairing",
            "finalizing",
            "cancel_requested",
            "waiting_for_input",
        )
        for run in self.service.store.list_runs(states=states):
            if self._stop.is_set():
                break
            self.service.process_next(run["run_id"])

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                # Do not log plugin or provider exception text, which can contain secrets.
                logger.error("Adaptive dispatcher iteration failed; durable state retained.")
            self._stop.wait(self.interval)

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._loop, name="adaptive-dispatcher", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
        return self._thread is None or not self._thread.is_alive()
