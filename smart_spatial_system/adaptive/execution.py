"""Transitional step adapter over the existing DAG runtime, not a second GIS engine.

Kernel 1.x exposes execute(plan), but no public resumable single-step boundary.
This adapter uses the existing resolver, argument builder and DagExecutor on a
single-node DAG. The controller owns acceptance and durable checkpoints.
"""

from __future__ import annotations

import dataclasses
import fcntl
import hashlib
import json
import os
import stat
import tempfile
import threading
import time
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from orchestrator.planning.capability_resolver import RegistryCapabilityResolver
from orchestrator.planning.dag import DagNode, DagPlan
from orchestrator.planning.dag_executor import DagExecutor, _build_kwargs


def json_value(value: Any) -> Any:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: json_value(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "model_dump"):
        return json_value(value.model_dump(mode="json"))
    if hasattr(value, "features") and isinstance(value.features, list):
        return {
            "type": "FeatureCollection",
            "features": json_value(value.features),
            "metadata": json_value(getattr(value, "metadata", {})),
        }
    if isinstance(value, Mapping):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    raise ValueError(f"Unsupported checkpoint value: {type(value).__name__}")


def canonical(value: Any) -> bytes:
    return json.dumps(
        json_value(value),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def fingerprint(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


class PrivateArtifactStore:
    """Immutable content-addressed JSON snapshots under a trusted context root."""

    def __init__(
        self,
        root: str | Path,
        *,
        context_id: str | None = None,
        max_storage_bytes: int | None = None,
        object_backend=None,
    ):
        requested = Path(root).absolute()
        if any(part.is_symlink() for part in (requested, *requested.parents)):
            raise ValueError("Artifact root must not contain symlinks")
        self.root = requested.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.context_id = context_id
        if object_backend is not None and getattr(object_backend, "scope_id", None) != context_id:
            raise ValueError("object backend scope must match artifact context")
        if max_storage_bytes is not None and max_storage_bytes < 0:
            raise ValueError("Invalid storage budget")
        self.max_storage_bytes = max_storage_bytes
        self.object_backend = object_backend
        self._lock = threading.RLock()
        self._lock_path = self.root / ".artifact-store.lock"
        binding = self.root / ".context.json"
        if context_id is not None:
            data = canonical({"context_id": context_id})
            try:
                fd = os.open(binding, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            except FileExistsError:
                if self._read(binding) != data:
                    raise ValueError("Artifact context mismatch")
            else:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(data)
        elif binding.exists():
            raise ValueError("Bound artifact store requires context_id")

    def _read(self, path: Path) -> bytes:
        if self.root.is_symlink():
            raise ValueError("Unsafe artifact root")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError as exc:
            raise ValueError("Missing or unsafe artifact") from exc
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("Unsafe artifact file")
            return stream.read()

    @contextmanager
    def _exclusive_store_lock(self):
        fd = os.open(self._lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "rb") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def put(self, value: Any) -> dict:
        payload = canonical(value)
        digest = hashlib.sha256(payload).hexdigest()
        path = self.root / (digest + ".json")
        with self._lock, self._exclusive_store_lock():
            if self.object_backend is not None:
                remote = self.object_backend.put(payload)
                if remote.get("sha256") != digest or remote.get("size_bytes") != len(payload):
                    raise ValueError("object backend returned an invalid manifest")
                return {**remote, "kind": "json", "context_id": self.context_id}
            if path.exists() or path.is_symlink():
                if self._read(path) != payload:
                    raise ValueError("Artifact integrity failure")
            else:
                size = sum(
                    p.lstat().st_size
                    for p in self.root.glob("*.json")
                    if not p.is_symlink() and p.name != ".context.json"
                )
                if (
                    self.max_storage_bytes is not None
                    and size + len(payload) > self.max_storage_bytes
                ):
                    raise ValueError("Artifact storage budget exceeded")
                fd, temporary = tempfile.mkstemp(prefix=".artifact-", dir=self.root)
                try:
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(payload)
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.replace(temporary, path)
                finally:
                    if os.path.exists(temporary):
                        os.unlink(temporary)
        manifest = {"sha256": digest, "size_bytes": len(payload), "kind": "json"}
        if self.context_id is not None:
            manifest["context_id"] = self.context_id
        return manifest

    def _digest(self, manifest: dict) -> str:
        digest = manifest.get("sha256", "")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError("Invalid artifact reference")
        if manifest.get("context_id") != self.context_id:
            raise ValueError("Artifact context mismatch")
        return digest

    def get(self, manifest: dict) -> Any:
        digest = self._digest(manifest)
        payload = (
            self.object_backend.get(manifest)
            if self.object_backend is not None
            else self._read(self.root / (digest + ".json"))
        )
        if (
            manifest.get("kind") != "json"
            or type(manifest.get("size_bytes")) is not int
            or len(payload) != manifest["size_bytes"]
            or hashlib.sha256(payload).hexdigest() != digest
        ):
            raise ValueError("Artifact integrity failure")
        return json.loads(payload)

    def cleanup_orphans(
        self, live_manifests, *, retention_seconds: float, now: float | None = None
    ) -> list[str]:
        """Explicit host reconciliation only; live refs must include all pinned runs.

        The host must exclude concurrent writers while selecting live manifests
        and collecting. No automatic GC occurs during put or startup.
        """
        if not isinstance(retention_seconds, (int, float)) or not 0 < retention_seconds < float(
            "inf"
        ):
            raise ValueError("Explicit positive retention is required")
        live = {self._digest(manifest) for manifest in live_manifests}
        cutoff = (time.time() if now is None else now) - retention_seconds
        removed = []
        with self._lock, self._exclusive_store_lock():
            if self.object_backend is not None:
                return self.object_backend.cleanup_orphans(
                    live, retention_seconds=retention_seconds, now=now
                )
            for path in sorted(self.root.glob("*.json")):
                digest = path.stem
                if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                    continue
                info = path.lstat()
                if stat.S_ISREG(info.st_mode) and digest not in live and info.st_mtime < cutoff:
                    path.unlink()
                    removed.append(digest)
        return removed


@dataclass
class StepOutcome:
    success: bool
    output: Any
    trace: list
    error: str | None = None
    structured_error: dict | None = None


class StepExecutionPort:
    def __init__(self, registry):
        self.registry = registry
        self.resolver = RegistryCapabilityResolver(registry)
        self.executor = DagExecutor(self.resolver)

    def arguments(self, node: DagNode, *, initial_inputs: dict, state: dict) -> dict:
        # Decode a fresh copy: capabilities cannot mutate stored input snapshots.
        kwargs = _build_kwargs(
            node,
            initial_inputs=initial_inputs,
            state=state,
            capability_fn=self.resolver(node.capability_name),
        )
        return json.loads(canonical(kwargs))

    def execute(self, node: DagNode, *, initial_inputs: dict, state: dict) -> StepOutcome:
        return self.execute_resolved(
            node, initial_inputs, state, self.resolver(node.capability_name)
        )

    @staticmethod
    def execute_resolved(node: DagNode, initial_inputs: dict, state: dict, capability_fn) -> StepOutcome:
        kwargs = _build_kwargs(
            node,
            initial_inputs=initial_inputs,
            state=state,
            capability_fn=capability_fn,
        )
        kwargs = json.loads(canonical(kwargs))
        isolated = replace(node, needs=[], inputs={}, static_params=kwargs)
        result = DagExecutor(lambda _name: capability_fn).execute(
            DagPlan(nodes=[isolated], output_nodes=[node.id])
        )
        return StepOutcome(
            result.success,
            result.outputs.get(node.id),
            result.trace,
            result.error,
            result.structured_error,
        )

    @staticmethod
    def iter_dataset_batches(reference, *, dataset_registry, batch_size=128):
        """Yield integrity-checked FeatureCollections without loading a snapshot whole."""
        ref = dataset_registry.resolve_dataset(reference)
        cursor = 0
        while cursor < ref.count:
            batch = dataset_registry.read_batch(ref, cursor=cursor, limit=batch_size)
            yield {"type": "FeatureCollection", "features": list(batch.features),
                   "metadata": dataset_registry.metadata(ref)}
            if batch.next_cursor is None:
                break
            cursor = batch.next_cursor
