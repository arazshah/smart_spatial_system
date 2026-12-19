"""Policy-gated transformations create a new immutable dataset snapshot."""
from dataclasses import dataclass

from shapely import make_valid
from shapely.geometry import mapping, shape

from .lineage import TransformationLineage


@dataclass(frozen=True)
class PreparationProposal:
    dataset_ref: object
    lineage: tuple[TransformationLineage, ...]
    status: str


def propose_preparation(ref, registry, policy):
    source = registry.resolve_dataset(ref)
    if not policy.get("repair_invalid_geometry"):
        return PreparationProposal(source, (), "no_change")
    changed, area_delta = 0, 0.0
    for feature in registry.iter_features(source):
        geometry = feature.get("geometry")
        if geometry:
            geom = shape(geometry)
            if not geom.is_valid:
                fixed = make_valid(geom)
                original_area = abs(geom.area)
                fixed_area = abs(fixed.area)
                area_delta += abs(fixed_area - original_area) / max(original_area, fixed_area, 1e-12)
                changed += 1
    if not changed:
        return PreparationProposal(source, (), "no_change")
    relative = area_delta / changed
    if relative > policy.get("max_relative_area_change", 0):
        return PreparationProposal(source, (TransformationLineage("geometry_repair", source.content_hash,
                                                           source.content_hash, changed, relative),), "approval_required")
    def transformed_features():
        for feature in registry.iter_features(source):
            item = dict(feature)
            geometry = item.get("geometry")
            if geometry:
                geom = shape(geometry)
                if not geom.is_valid:
                    item["geometry"] = mapping(make_valid(geom))
            yield item

    output = registry.register(
        source.id + "-prepared", transformed_features(), schema_ref=source.schema_ref,
        provenance_ref=source.provenance_ref, metadata=registry.metadata(source),
        provenance=registry.provenance(source), parent_ref=source, lineage_operation="geometry_repair",
        lineage_metadata={"affected_features": changed, "relative_area_change": relative})
    lineage = TransformationLineage("geometry_repair", source.content_hash, output.content_hash, changed, relative)
    return PreparationProposal(output, (lineage,), "prepared")
