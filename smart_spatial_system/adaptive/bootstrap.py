"""Server-owned wiring for an existing private OrchestratorService context."""

from pathlib import Path

from .context import DataContextService
from .controller import AdaptiveRunService
from .store import SQLiteRunStore


class _EnabledRegistry:
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    def resolve(self, name):
        return self.orchestrator._build_enabled_registry_view().resolve(name)


def create_adaptive_service(
    orchestrator,
    *,
    context_id,
    policy=None,
    planning_provider=None,
    decision_provider=None,
    input_resolver=None,
    artifact_store=None,
    run_store=None,
):
    """Use a host-selected context; browser metadata must never select this root.

    Upload IDs reuse the existing private upload loader. Other sources require
    an explicit host resolver that checks source ACL and network permissions.
    """
    root = Path(orchestrator.runtime_paths.root).resolve() / "adaptive"

    def resolve_upload(name, reference):
        if set(reference) != {"upload_ref"} or not isinstance(reference["upload_ref"], str):
            raise ValueError("Source requires an explicit authorized resolver")
        return orchestrator._resolve_input_references({"vector_ref": reference["upload_ref"]})[
            "vector"
        ]

    return AdaptiveRunService(
        run_store or SQLiteRunStore(root / "runs.sqlite3", context_id),
        _EnabledRegistry(orchestrator),
        root / "artifacts",
        context_id,
        policy=policy,
        planning_provider=planning_provider,
        decision_provider=decision_provider,
        data_context=DataContextService(input_resolver or resolve_upload),
        artifact_store=artifact_store,
    )
