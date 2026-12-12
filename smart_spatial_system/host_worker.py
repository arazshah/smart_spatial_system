"""One trusted host context per process. This module is NOT an OS sandbox."""

from __future__ import annotations

import os
import shutil
from importlib.resources import files
from pathlib import Path


def prepare_worker(root: str | Path) -> Path:
    """Seed private writable defaults once; never overwrite existing config."""
    root = Path(root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / "config" / "plugins"
    target.mkdir(parents=True, exist_ok=True)
    for source in (files("config") / "plugins").iterdir():
        if (
            source.is_file()
            and source.name.endswith((".yaml", ".yml", ".json"))
            and not (target / source.name).exists()
        ):
            with source.open("rb") as stream, (target / source.name).open("xb") as dest:
                shutil.copyfileobj(stream, dest)
    return root


def create_worker_app(*, auth_dependency=None, policy_dependency=None):
    """Uvicorn factory; configure env/cwd before starting the process.

    Host policy/auth hooks are additive to the configured server key. A trusted
    gateway must select this process from its authenticated identity, never from
    a browser-supplied tenant id. Filesystem/egress confinement is external.
    """
    from api.main import create_app
    from orchestrator.service import OrchestratorServiceConfig

    raw = os.environ.get("SMART_SPATIAL_CONTEXT_ROOT")
    if not raw or not Path(raw).is_absolute():
        raise ValueError(
            "SMART_SPATIAL_CONTEXT_ROOT must be an absolute private context directory."
        )
    root = Path(raw).resolve()
    if Path.cwd().resolve() != root:
        raise ValueError("Start each worker with its private context directory as cwd.")
    expected = root / "config/plugins"
    if Path(os.environ.get("GEOCHAT_PLUGIN_CONFIG_DIR", "")).resolve() != expected:
        raise ValueError(
            "GEOCHAT_PLUGIN_CONFIG_DIR must point to the private context config/plugins directory."
        )
    if not os.environ.get("SMART_SPATIAL_API_KEY") and auth_dependency is None:
        raise ValueError("A host worker requires server-side authentication.")
    return create_app(
        service_config=OrchestratorServiceConfig(
            runtime_dir=root / "var",
            weights_path=root / "weights/router_weights.json",
            plugin_state_path=root / "config/plugin_state.json",
            history_path=root / "var/history.json",
        ),
        auth_dependency=auth_dependency,
        policy_dependency=policy_dependency,
    )
