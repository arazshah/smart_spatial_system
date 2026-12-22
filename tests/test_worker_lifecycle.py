import time

from smart_spatial_system.adaptive.workers import ResourceLimits, WorkerSupervisor


def test_blocked_plugin_timeout_releases_capacity_after_confirmed_death():
    supervisor = WorkerSupervisor(max_workers=1, cancel_grace_seconds=0.1)
    handle = supervisor.start(lambda: time.sleep(10), attempt_id="a1", limits=ResourceLimits(timeout_seconds=0.1))
    receipt = supervisor.terminate(handle)
    assert receipt.confirmed_dead
    assert supervisor.active_workers == 0


def test_worker_result_not_reported_terminated_without_confirmation():
    supervisor = WorkerSupervisor(max_workers=1, cancel_grace_seconds=0.2)
    handle = supervisor.start(lambda: time.sleep(0.02), attempt_id="a2", limits=ResourceLimits(timeout_seconds=1))
    receipt = supervisor.terminate(handle)
    assert receipt.confirmed_dead


def test_result_enforces_configured_timeout_and_releases_capacity():
    supervisor = WorkerSupervisor(max_workers=1, cancel_grace_seconds=0.1)
    handle = supervisor.start(
        lambda: time.sleep(10), attempt_id="timeout", limits=ResourceLimits(timeout_seconds=0.1)
    )
    try:
        supervisor.result(handle)
    except TimeoutError:
        pass
    else:
        raise AssertionError("configured worker timeout was ignored")
    assert supervisor.active_workers == 0


def test_worker_applies_process_cpu_and_memory_limits():
    import os

    import pytest

    if os.name != "posix":
        pytest.skip("resource limits use POSIX setrlimit")
    import resource

    limits = ResourceLimits(timeout_seconds=2, memory_bytes=4 * 1024**3, cpu_seconds=3)
    supervisor = WorkerSupervisor(max_workers=1)
    handle = supervisor.start(
        lambda: (resource.getrlimit(resource.RLIMIT_AS), resource.getrlimit(resource.RLIMIT_CPU)),
        attempt_id="limits",
        limits=limits,
    )
    memory, cpu = supervisor.result(handle)
    assert memory == (limits.memory_bytes, limits.memory_bytes)
    assert cpu == (limits.cpu_seconds, limits.cpu_seconds)
