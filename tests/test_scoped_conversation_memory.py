from datetime import datetime, timedelta, timezone

from smart_spatial_system.adaptive.conversation_store import ScopedConversationStore


def test_scope_expiry_and_user_correction_override_old_preference(tmp_path):
    store = ScopedConversationStore(tmp_path / "memory.sqlite", ttl=timedelta(days=30))
    now = datetime.now(timezone.utc)
    store.save("scope-a", "c1", {"preferred_unit": "hectare"}, now=now)
    assert store.load_context("scope-b", "c1", now=now) == {}
    assert store.load_context("scope-a", "c1", now=now)["preferred_unit"] == "hectare"
    store.save("scope-a", "c1", {"preferred_unit": "m2"}, now=now + timedelta(days=1))
    assert store.load_context("scope-a", "c1", now=now + timedelta(days=2))["preferred_unit"] == "m2"
    assert store.expire_context(now=now + timedelta(days=40)) == 1


def test_opt_out_and_delete_remove_memory(tmp_path):
    store = ScopedConversationStore(tmp_path / "memory.sqlite")
    now = datetime.now(timezone.utc)
    store.save("s", "c", {"preferred_unit": "x"}, now=now, opt_out=True)
    assert store.load_context("s", "c", now=now) == {}
    store.save("s", "c", {"preferred_unit": "x"}, now=now)
    assert store.delete("s", "c") == 1
    assert store.load_context("s", "c", now=now) == {}


def test_secret_or_unrecognized_context_is_never_persisted(tmp_path):
    import pytest

    store = ScopedConversationStore(tmp_path / "memory.sqlite")
    with pytest.raises(ValueError, match="preference"):
        store.save("s", "c", {"api_key": "secret"})
