"""Stable run and artifact storage API available as ``s3geo.storage``."""

from importlib import import_module

_EXPORTS = {
    "ObjectArtifactStore": "artifacts.ObjectArtifactStore",
    "PostgreSQLConnectionFactory": "postgres.PostgreSQLConnectionFactory",
    "PostgreSQLRunStore": "postgres.PostgreSQLRunStore",
    "PostgreSQLUnavailable": "postgres.PostgreSQLUnavailable",
    "SnapshotMigrationService": "sqlite.SnapshotMigrationService",
    "SQLiteRunStore": "sqlite.SQLiteRunStore",
}
__all__ = list(_EXPORTS)


def __getattr__(name: str):
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute_name = target.split(".", 1)
    value = getattr(
        import_module(f"smart_spatial_system.adaptive.storage.{module_name}"), attribute_name
    )
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
