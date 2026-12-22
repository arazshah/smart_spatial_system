from smart_spatial_system.adaptive.data_preparation import propose_preparation
from smart_spatial_system.adaptive.datasets import DatasetRegistry


def test_geometry_repair_records_loss_and_preserves_original(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    bowtie = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0,0],[2,2],[0,2],[2,0],[0,0]]]},
              "properties": {"id": "a"}}
    original = registry.register("input", [bowtie], schema_ref="s1", provenance_ref="p1")
    proposal = propose_preparation(original, registry, {"repair_invalid_geometry": True,
                                                        "max_relative_area_change": 1.01})
    assert registry.resolve_dataset(original).content_hash == original.content_hash
    assert proposal.dataset_ref.content_hash != original.content_hash
    assert proposal.lineage[0].operation == "geometry_repair"
    assert proposal.lineage[0].original_content_hash == original.content_hash
    assert proposal.lineage[0].relative_area_change is not None


def test_transform_lineage_is_durable_and_links_original_version(tmp_path):
    registry = DatasetRegistry(tmp_path, scope="tenant-a")
    feature = {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0,0],[2,2],[0,2],[2,0],[0,0]]]},
               "properties": {"id": "a"}}
    original = registry.register("input", [feature], schema_ref="s1", provenance_ref="p1")
    result = propose_preparation(original, registry, {"repair_invalid_geometry": True,
                                                      "max_relative_area_change": 1.01})
    lineage = registry.lineage(result.dataset_ref)
    assert lineage[0]["parent_hash"] == original.content_hash
    assert lineage[0]["operation"] == "geometry_repair"
