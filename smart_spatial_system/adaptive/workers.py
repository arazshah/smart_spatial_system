"""Private process workers with confirmed termination and bounded admission."""

from __future__ import annotations

import math
import multiprocessing
import os
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class ResourceLimits:
    timeout_seconds: float = 300.0
    memory_bytes: int | None = None
    cpu_seconds: int | None = None

    def __post_init__(self):
        if (not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0
                or (self.memory_bytes is not None and self.memory_bytes <= 0)
                or (self.cpu_seconds is not None and self.cpu_seconds <= 0)):
            raise ValueError("worker limits must be positive")


@dataclass(frozen=True)
class WorkerHandle:
    attempt_id: str
    process: object
    started_at: float
    timeout_seconds: float


@dataclass(frozen=True)
class TerminationReceipt:
    attempt_id: str
    confirmed_dead: bool
    exit_code: int | None


def _entry(target, limits, send):
    try:
        _apply_limits(limits)
        send.send((True, target()))
    except BaseException as exc:
        send.send((False, type(exc).__name__))
    finally:
        send.close()


def _apply_limits(limits):
    if os.name == "posix" and (limits.memory_bytes or limits.cpu_seconds):
        import resource

        if limits.memory_bytes:
            resource.setrlimit(resource.RLIMIT_AS, (limits.memory_bytes, limits.memory_bytes))
        if limits.cpu_seconds:
            resource.setrlimit(resource.RLIMIT_CPU, (limits.cpu_seconds, limits.cpu_seconds))


def _serialized_entry(payload, limits, send):
    try:
        _apply_limits(limits)
        import cloudpickle

        target = cloudpickle.loads(payload)
        _entry(target, limits, send)
    except BaseException as exc:
        try:
            send.send((False, type(exc).__name__))
        except (BrokenPipeError, OSError):
            pass
        finally:
            send.close()


class WorkerSupervisor:
    def __init__(self, *, max_workers=4, cancel_grace_seconds=5.0):
        if max_workers < 1 or cancel_grace_seconds < 0:
            raise ValueError("invalid supervisor limits")
        self.max_workers = max_workers
        self.cancel_grace_seconds = cancel_grace_seconds
        self._active = {}
        method = "forkserver" if "forkserver" in multiprocessing.get_all_start_methods() else "spawn"
        self._ctx = multiprocessing.get_context(method)

    @property
    def active_workers(self):
        self._reap()
        return len(self._active)

    def _reap(self):
        for key, (process, recv) in list(self._active.items()):
            if not process.is_alive():
                process.join()
                recv.close()
                self._active.pop(key, None)

    def start(self, target, *, attempt_id, limits):
        self._reap()
        if (not attempt_id or not callable(target) or attempt_id in self._active
                or not isinstance(limits, ResourceLimits)):
            raise ValueError("invalid or duplicate worker attempt")
        if os.name != "posix" and (limits.memory_bytes is not None or limits.cpu_seconds is not None):
            raise RuntimeError("worker resource limits are unsupported on this operating system")
        if len(self._active) >= self.max_workers:
            raise RuntimeError("resource_busy")
        try:
            import cloudpickle

            payload = cloudpickle.dumps(target)
        except Exception as exc:
            raise ValueError("worker target is not serializable") from exc
        recv, send = self._ctx.Pipe(duplex=False)
        process = self._ctx.Process(target=_serialized_entry, args=(payload, limits, send), daemon=True)
        process.start()
        send.close()
        self._active[attempt_id] = (process, recv)
        return WorkerHandle(attempt_id, process, time.monotonic(), limits.timeout_seconds)

    def terminate(self, handle):
        entry = self._active.get(handle.attempt_id)
        if entry is None:
            return TerminationReceipt(handle.attempt_id, not handle.process.is_alive(), handle.process.exitcode)
        process, recv = entry
        process.join(timeout=self.cancel_grace_seconds)
        if process.is_alive():
            process.terminate()
            process.join(timeout=self.cancel_grace_seconds)
        if process.is_alive():
            process.kill()
            process.join(timeout=self.cancel_grace_seconds)
        confirmed = not process.is_alive() and process.exitcode is not None
        if confirmed:
            recv.close()
            self._active.pop(handle.attempt_id, None)
        return TerminationReceipt(handle.attempt_id, confirmed, process.exitcode)

    def result(self, handle, timeout=None):
        entry = self._active.get(handle.attempt_id)
        if entry is None:
            raise KeyError(handle.attempt_id)
        process, recv = entry
        wait_for = timeout if timeout is not None else max(
            0, handle.started_at + handle.timeout_seconds - time.monotonic()
        )
        process.join(timeout=wait_for)
        if process.is_alive():
            receipt = self.terminate(handle)
            if not receipt.confirmed_dead:
                raise RuntimeError("worker termination could not be confirmed")
            raise TimeoutError("worker timed out")
        try:
            ok, value = recv.recv()
        except EOFError:
            ok, value = False, "worker_exited_without_result"
        recv.close()
        self._active.pop(handle.attempt_id, None)
        if not ok:
            raise RuntimeError(value)
        return value
