"""Synchronous library driver over the same adaptive application service.

The caller owns the service, storage, policy and execution context. Reaching
this driver's step cap leaves the durable run resumable; it is not cancellation.
"""

from typing import Any

_TERMINAL = frozenset({"succeeded", "partially_succeeded", "failed", "blocked", "cancelled"})


def analyze(
    service: Any, query: str, inputs: dict, *, max_steps: int = 100, **submit_options: Any
) -> dict:
    """Submit and drive a run until it finishes, needs input, or exhausts the step cap.

    No provider or GIS logic lives here. The run service remains authoritative
    for budgets, permissions, cancellation, snapshots and state transitions.
    """
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1:
        raise ValueError("max_steps must be a positive integer")
    run = service.submit(query, inputs, **submit_options)
    run_id = run["run_id"]
    calls = 0
    while run["state"] not in _TERMINAL and calls < max_steps:
        if run["state"] == "waiting_for_input" and not (
            run.get("question", {}).get("kind") == "repair_plan"
            and getattr(service, "decision_provider", None)
            and getattr(service, "planning_provider", None)
        ):
            break
        previous = run
        run = service.process_next(run_id)
        calls += 1
        if run == previous:
            break
    run = service.get(run_id)
    terminal = run["state"] in _TERMINAL
    return {
        "run": run,
        "result": service.result(run_id) if terminal else None,
        "step_limit_reached": not terminal
        and run["state"] != "waiting_for_input"
        and calls >= max_steps,
    }
