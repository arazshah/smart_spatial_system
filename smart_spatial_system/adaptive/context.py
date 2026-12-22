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

    def __init__(self, resolver: Callable[[str, Mapping], Any] | None = None,
                 dataset_registry=None, profile_policy=None):
        self.resolver = resolver
        self.dataset_registry = dataset_registry
        self.profile_policy = profile_policy or {"mode": "sample", "sample_size": 512, "seed": 1729}

    def prepare(self, inputs: Mapping[str, Any]) -> dict:
        from .datasets import DatasetSource

        prepared = {}
        for name, value in inputs.items():
            is_source_ref = isinstance(value, Mapping) and ({"source_ref", "upload_ref"} & value.keys())
            if isinstance(value, Mapping) and "dataset_ref" in value:
                if set(value) != {"dataset_ref"} or self.dataset_registry is None:
                    raise ValueError("dataset reference requires trusted registry")
                ref = self.dataset_registry.resolve_dataset(value["dataset_ref"])
                prepared[name] = {"dataset_ref": ref.to_wire()}
            else:
                resolved_source = None
                if self.dataset_registry is not None and self.resolver is not None and is_source_ref:
                    resolved_source = self.resolver(name, value)
                    if isinstance(resolved_source, DatasetSource):
                        ref = self.dataset_registry.register(
                            name, resolved_source.features, schema_ref=resolved_source.schema_ref,
                            provenance_ref=resolved_source.provenance_ref,
                            metadata=resolved_source.metadata, provenance=resolved_source.provenance)
                        prepared[name] = {"dataset_ref": ref.to_wire()}
                        continue
                    value = resolved_source
                resolved = self.resolve({name: value})[name]
                if self.dataset_registry is not None:
                    provenance = "source:resolved" if is_source_ref else "inline:resolved"
                    ref = self.dataset_registry.register(name, resolved["features"],
                                                         schema_ref="inline:auto", provenance_ref=provenance,
                                                         metadata={**resolved.get("metadata", {}),
                                                                   "crs": resolved.get("crs")})
                    if len(resolved["features"]) > 1000:
                        prepared[name] = {"dataset_ref": ref.to_wire()}
                        continue
                prepared[name] = resolved
        return prepared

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
        if any(isinstance(value, Mapping) and "dataset_ref" in value for value in inputs.values()):
            layers = []
            provenance = {}
            for name, value in inputs.items():
                if isinstance(value, Mapping) and "dataset_ref" in value:
                    if self.dataset_registry is None:
                        raise ValueError("dataset registry required")
                    ref = self.dataset_registry.resolve_dataset(value["dataset_ref"])
                    from .profiling import profile_dataset
                    quality = profile_dataset(ref, self.dataset_registry, self.profile_policy)
                    layers.append({"name": name, "kind": "vector", "feature_count": ref.count,
                                   "fields": list(quality.fields), "quality": {
                                       "mode": quality.mode, "examined_count": quality.examined_count,
                                       "scanned_count": quality.scanned_count,
                                       "full_coverage": quality.full_coverage,
                                       "quality_certainty": quality.quality_certainty,
                                       "null_counts": quality.null_counts,
                                       "missing_counts": quality.missing_counts,
                                       "numeric_ranges": quality.numeric_ranges,
                                       "invalid_geometry_count": quality.invalid_geometry_count,
                                       "duplicate_identity_count": quality.duplicate_identity_count,
                                       "valid_geometry_count": quality.valid_geometry_count,
                                       "coordinate_decimal_places": quality.coordinate_decimal_places,
                                       "extent": quality.extent, "coverage_status": quality.coverage_status,
                                       "crs": quality.crs,
                                       "geometry_types": list(quality.geometry_types)}})
                    provenance[name] = {"kind": "dataset_ref", "content_sha256": ref.content_hash,
                                        "provenance_ref": ref.provenance_ref,
                                        "dataset_provenance": self.dataset_registry.provenance(ref)}
                else:
                    resolved = self.resolve({name: value})
                    layers.extend(json_value(describe_input_layers(resolved, sample_values=False)))
                    provenance[name] = {"kind": "materialized_vector",
                                        "content_sha256": fingerprint(resolved[name])}
            return {"layers": layers, "extent": None, "provenance": provenance}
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
