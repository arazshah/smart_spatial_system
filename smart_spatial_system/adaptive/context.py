"""Shared, vector-only input materialization using trusted host source loaders."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

from orchestrator.planning.input_data_extent import derive_input_data_extent
from orchestrator.planning.input_layers import describe_input_layers

from .execution import canonical, fingerprint, json_value


class DataContextService:
    """The resolver is host-injected, authorization-aware, and must return data.

    Reference strings are opaque to this class: it never opens URLs or paths.
    Host adapters can reuse UploadReferenceResolver or connector services.
    """

    def __init__(self, resolver: Callable[[str, Mapping], Any] | None = None):
        self.resolver = resolver

    def resolve(self, inputs: Mapping[str, Any]) -> dict:
        if not isinstance(inputs, Mapping):
            raise ValueError("Named inputs are required")
        resolved = {}
        for name, value in inputs.items():
            if not isinstance(name, str) or not name or len(name) > 128:
                raise ValueError("Invalid input name")
            if isinstance(value, Mapping) and ({"upload_ref", "source_ref"} & value.keys()):
                if len(value) != 1:
                    raise ValueError("A source reference must have one reference kind")
                if self.resolver is None:
                    raise ValueError("Source references require a trusted resolver")
                value = self.resolver(name, value)
            value = json_value(value)
            if (
                not isinstance(value, dict)
                or value.get("type") != "FeatureCollection"
                or not isinstance(value.get("features"), list)
            ):
                raise ValueError("Adaptive input must be a materialized FeatureCollection")
            # Loader/config metadata may include connection strings or credentials.
            # Preserve only spatial facts; never expose opaque source parameters.
            metadata = value.get("metadata") or {}
            safe = {
                key: metadata[key]
                for key in ("crs", "geometry_type")
                if key in metadata and isinstance(metadata[key], (str, int))
            }
            output = {"type": "FeatureCollection", "features": value["features"], "metadata": safe}
            if "crs" in value:
                output["crs"] = value["crs"]
            resolved[name] = json.loads(canonical(output))
        return resolved

    def profile(self, inputs: Mapping[str, Any]) -> dict:
        materialized = self.resolve(inputs)
        return json.loads(
            canonical(
                {
                    "layers": describe_input_layers(materialized, sample_values=False),
                    "extent": derive_input_data_extent(materialized),
                    "provenance": {
                        name: {"kind": "materialized_vector", "content_sha256": fingerprint(value)}
                        for name, value in materialized.items()
                    },
                }
            )
        )
