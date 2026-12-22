"""Versioned adapter boundary for a single execution authority per attempt."""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Any, Callable


class RuntimeVersionError(ValueError):
    """Raised when a run requests an incompatible runtime contract."""


@dataclass(frozen=True)
class StepRequest:
    run_id: str
    attempt_id: str
    step_id: str
    runtime_version: str


class RuntimeBridge:
    def __init__(self, executor: Callable[[StepRequest], Any], *, runtime_version: str):
        if not callable(executor) or not runtime_version:
            raise ValueError("executor and runtime version are required")
        self._executor = executor
        self.runtime_version = runtime_version
        self._lock = RLock()
        self._results: dict[tuple[str, str], tuple[StepRequest, Any]] = {}

    @staticmethod
    def request(*, run_id, attempt_id, step_id, runtime_version):
        if not all(isinstance(value, str) and value for value in (run_id, attempt_id, step_id, runtime_version)):
            raise ValueError("invalid step request")
        return StepRequest(run_id, attempt_id, step_id, runtime_version)

    def execute_once(self, request: StepRequest):
        if request.runtime_version != self.runtime_version:
            raise RuntimeVersionError("runtime version mismatch")
        with self._lock:
            key = (request.run_id, request.attempt_id)
            if key in self._results:
                original, result = self._results[key]
                if original != request:
                    raise ValueError("attempt identity was reused for a different step")
                return result
            result = self._executor(request)
            self._results[key] = (request, result)
            return result
