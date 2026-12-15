import os
import time

import pytest

from smart_spatial_system.adaptive.execution import PrivateArtifactStore


def test_context_binding_size_verification_and_budget(tmp_path):
    store = PrivateArtifactStore(tmp_path, context_id="a", max_storage_bytes=8)
    manifest = store.put({"x": 1})
    assert manifest["context_id"] == "a"
    with pytest.raises(ValueError):
        store.get({**manifest, "size_bytes": 1})
    with pytest.raises(ValueError):
        PrivateArtifactStore(tmp_path, context_id="b").get(manifest)
    with pytest.raises(ValueError, match="budget"):
        store.put({"long": "value"})


def test_orphan_cleanup_preserves_live_and_recent(tmp_path):
    store = PrivateArtifactStore(tmp_path, context_id="a")
    live, orphan, recent = [store.put({"x": n}) for n in range(3)]
    for ref in (live, orphan):
        os.utime(tmp_path / (ref["sha256"] + ".json"), (1, 1))
    removed = store.cleanup_orphans([live], retention_seconds=60, now=time.time())
    assert removed == [orphan["sha256"]]
    assert store.get(live) == {"x": 0}
    assert store.get(recent) == {"x": 2}


def test_symlinks_are_never_followed(tmp_path):
    store = PrivateArtifactStore(tmp_path / "artifacts")
    ref = store.put({"x": 1})
    path = store.root / (ref["sha256"] + ".json")
    outside = tmp_path / "outside"
    path.rename(outside)
    path.symlink_to(outside)
    with pytest.raises(ValueError):
        store.get(ref)
    with pytest.raises(ValueError):
        store.put({"x": 1})


def test_cleanup_requires_retention_and_valid_scoped_live_set(tmp_path):
    store = PrivateArtifactStore(tmp_path, context_id="a")
    ref = store.put({"x": 1})
    with pytest.raises(ValueError):
        store.cleanup_orphans([], retention_seconds=0)
    with pytest.raises(ValueError):
        store.cleanup_orphans([{**ref, "context_id": "b"}], retention_seconds=1)
    assert store.get(ref) == {"x": 1}


def test_missing_or_corrupted_artifact_never_restores(tmp_path):
    store = PrivateArtifactStore(tmp_path)
    ref = store.put({"x": 1})
    path = store.root / (ref["sha256"] + ".json")
    path.write_text('{"x":2}')
    with pytest.raises(ValueError):
        store.get(ref)
    path.unlink()
    with pytest.raises(ValueError):
        store.get(ref)
