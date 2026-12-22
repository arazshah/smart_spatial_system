"""Poll persisted work; never confuse HTTP disconnect with computation cancellation."""

import logging
import uuid
from threading import Event, Thread

logger = logging.getLogger(__name__)


class AdaptiveDispatcher:
    def __init__(self, service, interval=0.1, *, scheduler=None, services=None):
        if interval <= 0:
            raise ValueError("interval must be positive")
        self.services = dict(services or {service.context_id: service})
        if not self.services or any(key != item.context_id for key, item in self.services.items()):
            raise ValueError("dispatcher services must be keyed by trusted context")
        if scheduler is None:
            from .scheduler import Scheduler

            first = next(iter(self.services.values()))
            path = getattr(first.store, "path", getattr(first, "_store_path", ":memory:"))
            scheduler = Scheduler(":memory:" if path == ":memory:" else str(path) + ".queue.sqlite")
        self.scheduler = scheduler
        self.worker_id = "adaptive-dispatcher:" + uuid.uuid4().hex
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
        )
        for context_id, service in self.services.items():
            for run in service.store.list_runs(states=states):
                if self._stop.is_set():
                    return
                self.scheduler.enqueue(context_id, run["run_id"])
        lease = self.scheduler.claim_ready(self.worker_id, contexts=self.services)
        if lease is None:
            return
        service = self.services[lease.context_id]
        heartbeat_stop = Event()
        lease_lost = Event()

        def renew_lease():
            nonlocal lease
            cadence = max(0.1, self.scheduler.lease_seconds / 3)
            while not heartbeat_stop.wait(cadence):
                try:
                    lease = self.scheduler.renew(lease)
                except Exception:
                    lease_lost.set()
                    return

        heartbeat = Thread(target=renew_lease, name="adaptive-lease-heartbeat", daemon=True)
        heartbeat.start()
        try:
            run = service.process_next(lease.run_id)
        except Exception:
            heartbeat_stop.set()
            heartbeat.join(timeout=1)
            if not lease_lost.is_set():
                self.scheduler.ack(lease, terminal=False)
            raise
        heartbeat_stop.set()
        heartbeat.join(timeout=1)
        if lease_lost.is_set():
            return
        idle = run["state"] in {"succeeded", "partially_succeeded", "failed", "blocked",
                                "cancelled", "waiting_for_input"}
        self.scheduler.ack(lease, terminal=idle)
        telemetry = getattr(service, "telemetry", None)
        if telemetry is not None:
            try:
                telemetry.record_assessment({
                    "queue_wait_seconds": max(0.0, lease.claimed_at - lease.enqueued_at),
                    "runs_processed": 1,
                })
            except Exception:
                service.telemetry_failures = getattr(service, "telemetry_failures", 0) + 1

    def _loop(self):
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                # Do not log plugin or provider exception text, which can contain secrets.
                logger.error("Adaptive dispatcher iteration failed; durable state retained.")
            self._stop.wait(self.interval)

    def run_forever(self):
        """Run the durable queue loop in a dedicated host worker process."""
        self._stop.clear()
        self._loop()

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
