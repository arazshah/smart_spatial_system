"""Bounded-cardinality telemetry that excludes user payloads and secrets."""

import math
from collections import Counter

_ALLOWED = {"run_id", "goal_id", "plan_id", "attempt_id", "stage", "status", "issue_class"}
_FORBIDDEN = {"query", "prompt", "input", "output", "token", "api_key", "geometry", "payload"}


class SafeTelemetry:
    def __init__(self, sink=None, *, max_series=1000):
        if max_series < 1:
            raise ValueError("max_series must be positive")
        self.sink = sink or (lambda event: None)
        self.max_series = max_series
        self._metrics = Counter()

    def record_transition(self, event):
        if not isinstance(event, dict) or set(event) - _ALLOWED:
            raise ValueError("telemetry fields are not allowlisted")
        safe = {key: value for key, value in event.items() if key not in _FORBIDDEN}
        self.sink(safe)

    def record_assessment(self, metrics):
        for name, value in metrics.items():
            if (name in _FORBIDDEN or isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("invalid telemetry metric")
            if len(self._metrics) >= self.max_series and name not in self._metrics:
                raise ValueError("telemetry cardinality limit exceeded")
            self._metrics[name] += value

    @property
    def metrics(self):
        return dict(self._metrics)
