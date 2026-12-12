"""Fail-closed HTTP projection. Internal plugin configuration stays server-side.

Only reviewed, typed public fields are exposed. Unknown plugins are metadata-only;
adding a plugin here is a security decision, not automatic schema inference.
"""

from __future__ import annotations

import math
from typing import Any

import yaml
from fastapi import HTTPException

from orchestrator.plugin_config_store import read_plugin_config, write_plugin_config
from smart_spatial_system.application.services.public_settings import public_runtime  # noqa: F401

_COMMON = {
    "default_engine": ("python", "numpy", "shapely", "auto", "rasterio", "geopandas"),
    "coordinate_precision": int,
    "preserve_metadata": bool,
    "warn_if_geographic_crs": bool,
}
PUBLIC_FIELDS = {
    "buffer_analysis": {
        "default_distance": float,
        "default_units": ("meters", "kilometers", "degrees"),
        "default_quad_segs": int,
        "default_engine": ("auto", "shapely", "geopandas", "python"),
        "default_dissolve": bool,
        "allow_negative_distance": bool,
        "preserve_properties": bool,
    },
    "raster_threshold": {
        **_COMMON,
        "default_band_index": int,
        "default_operator": ("gt", "gte", "lt", "lte", "eq", "ne", "between"),
        **dict.fromkeys(
            [
                "default_threshold",
                "default_min_value",
                "default_max_value",
                "true_value",
                "false_value",
                "default_nodata",
                "default_output_nodata",
            ],
            float,
        ),
        "inclusive_min": bool,
        "inclusive_max": bool,
    },
    "ndvi_calculator": {
        **_COMMON,
        "default_red_band": int,
        "default_nir_band": int,
        **dict.fromkeys(
            ["default_nodata", "division_by_zero_value", "output_min", "output_max"], float
        ),
        "clip_output": bool,
    },
}


def _valid(value: Any, rule: Any) -> bool:
    if value is None:
        return True
    if isinstance(rule, tuple):
        return type(value) is str and value in rule
    if rule is float:
        return type(value) in (float, int) and math.isfinite(value)
    return type(value) is rule


def public_config(plugin_id: str) -> dict:
    schema = PUBLIC_FIELDS.get(plugin_id)
    # Never read raw file contents for an unknown schema.
    result = {
        "plugin_id": plugin_id,
        "editable": schema is not None,
        "parsed": {},
        "raw_yaml": "",
        "example_raw_yaml": None,
        "example_exists": False,
        "path": f"config/plugins/{plugin_id}.yaml",
        "public_fields": sorted(schema or {}),
    }
    if schema is None:
        return result
    try:
        private = read_plugin_config(plugin_id)
    except Exception:
        raise HTTPException(
            400, "Plugin configuration cannot be read. Contact the server operator."
        ) from None
    result["exists"] = private["exists"]
    result["parsed"] = {
        key: value
        for key, value in private["parsed"].items()
        if key in schema and _valid(value, schema[key])
    }
    result["raw_yaml"] = yaml.safe_dump(result["parsed"], sort_keys=False)
    return result


def update_public_config(plugin_id: str, payload: dict) -> dict:
    schema = PUBLIC_FIELDS.get(plugin_id)
    if schema is None:
        raise HTTPException(403, "This plugin configuration is managed by the server operator.")
    try:
        if set(payload) - {"raw_yaml", "parsed"} or ("raw_yaml" in payload) == (
            "parsed" in payload
        ):
            raise ValueError
        patch = yaml.safe_load(payload["raw_yaml"]) if "raw_yaml" in payload else payload["parsed"]
        if not isinstance(patch, dict) or any(
            key not in schema or not _valid(value, schema[key]) for key, value in patch.items()
        ):
            raise ValueError
        private = read_plugin_config(plugin_id)["parsed"]
        private.update(patch)
        write_plugin_config(plugin_id, parsed=private)
    except Exception:
        raise HTTPException(
            400,
            "Invalid public plugin configuration. Only documented public fields and types are accepted.",
        ) from None
    return {"plugin_id": plugin_id, "written": True, "keys": sorted(patch)}
