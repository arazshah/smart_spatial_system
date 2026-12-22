from smart_spatial_system.adaptive.cache import ScopedCache, cache_key
from smart_spatial_system.adaptive.execution import PrivateArtifactStore
from smart_spatial_system.adaptive.retention import collect_garbage


def test_gc_preserves_live_runs_and_cache_never_survives_acl_or_data_change(tmp_path):
    artifacts = PrivateArtifactStore(tmp_path, context_id="tenant-a")
    live = artifacts.put({"run": "live"})
    old = artifacts.put({"run": "old"})
    old_path = tmp_path / (old["sha256"] + ".json")
    import os
    os.utime(old_path, (1, 1))
    report = collect_garbage(
        artifacts, live_refs=[live["sha256"]], reference_lock=nullcontext(), pinned_refs=[],
        older_than_seconds=10, now=100
    )
    assert old["sha256"] in report.eligible
    assert artifacts.get(live) == {"run": "live"}

    identity = {"data_hash": "d1", "method_hash": "m1", "plugin_hash": "p1", "goal_hash": "g1"}
    key = cache_key(identity, scope_id="tenant-a", acl_revision="acl-1")
    cache = ScopedCache(tmp_path / "cache.sqlite")
    ref = {"sha256": "d" * 64, "context_id": "tenant-a"}
    cache.put(key, scope_id="tenant-a", acl_revision="acl-1", data_hash="d1", artifact_ref=ref)
    assert cache.get(key, scope_id="tenant-a", acl_revision="acl-1", data_hash="d1", authorized=True) == ref
    assert ScopedCache(tmp_path / "cache.sqlite").get(
        key, scope_id="tenant-a", acl_revision="acl-1", data_hash="d1", authorized=True
    ) == ref
    assert cache.get(key, scope_id="tenant-a", acl_revision="acl-2", data_hash="d1", authorized=True) is None
    assert cache.get(key, scope_id="tenant-a", acl_revision="acl-1", data_hash="d2", authorized=True) is None
    assert cache.get(key, scope_id="tenant-a", acl_revision="acl-1", data_hash="d1", authorized=False) is None
from contextlib import nullcontext
