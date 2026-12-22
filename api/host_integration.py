"""Operation hints for host authorization. Identity still comes from host auth.

A hint is not an ACL or a sandbox: hosts must also constrain plugin modules,
connections, paths and execution privileges for each worker.
"""

import json

from fastapi import Request

from smart_spatial_system.application.services.execution_context import explicit_runtime_only
from smart_spatial_system.application.services.system_status_query_handler import (
    is_system_status_query,
)


async def classify_operation(request: Request) -> None:
    path, method = request.scope["path"], request.method
    root = request.scope.get("root_path", "").rstrip("/")
    if root and path.startswith(root + "/"):
        path = path[len(root):]
    if path == "/analysis-runs" or path.startswith("/analysis-runs/"):
        if method == "GET" and (
            any(path.endswith(suffix) for suffix in ("/events", "/result"))
            or "/artifacts/" in path
        ):
            operation = "analysis-runs.export"
        elif method == "GET":
            operation = "analysis-runs.read"
        elif path.endswith("/cancellation"):
            operation = "analysis-runs.cancel"
        elif path.endswith("/clarifications"):
            operation = "analysis-runs.respond"
        else:
            operation = "analysis-runs.execute"
    elif path == "/query":
        try:
            body = await request.json()
        except (json.JSONDecodeError, UnicodeDecodeError):
            body = {}
        operation = (
            "runtime.read"
            if isinstance(body, dict) and is_system_status_query(body.get("query", ""))
            else "query.execute"
        )
    elif path.startswith("/settings/runtime"):
        operation = "runtime.read"
    elif path.startswith("/settings/llm/"):
        operation = "llm.smoke-test"
    elif path.startswith("/plugins"):
        operation = (
            "plugins.config." + ("read" if method == "GET" else "write")
            if path.endswith("/config")
            else "plugins." + ("read" if method == "GET" else "write")
        )
    elif path.startswith("/weights"):
        operation = "weights.read" if method == "GET" else "weights.write"
    elif (path.startswith("/data-sources/") or path == "/connectors/preview") and method == "POST":
        operation = "data-sources.connect"
    else:
        operation = "workspace.read" if method == "GET" else "workspace.write"
    request.state.smart_spatial_operation = operation
    token = explicit_runtime_only.set(True)
    try:
        yield
    finally:
        explicit_runtime_only.reset(token)
