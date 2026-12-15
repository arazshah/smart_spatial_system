"""Freeze runtime configuration while opt-in runs rely on its version."""

from fastapi import HTTPException, Request

_TERMINAL = {"succeeded", "partially_succeeded", "failed", "blocked", "cancelled"}


def guard_runtime_mutation(request: Request):
    if request.method not in {"PUT", "PATCH", "POST", "DELETE"}:
        return
    path = request.scope["path"]
    root = request.scope.get("root_path", "").rstrip("/")
    if root and path.startswith(root + "/"):
        path = path[len(root) :]
    if not (path == "/plugins" or path.startswith("/plugins/")):
        return
    service = getattr(request.app.state, "adaptive_service", None)
    if service is None:
        return
    try:
        active = any(run["state"] not in _TERMINAL for run in service.store.list_runs())
    except Exception:
        raise HTTPException(
            503, "Adaptive state is unavailable; configuration write denied."
        ) from None
    if active:
        raise HTTPException(409, "Runtime configuration is frozen while adaptive runs are active.")
