from smart_spatial_system.adaptive.semantic_binding import (
    bind_data,
    dictionary_from_semantic_context,
)


def test_ambiguous_area_units_require_clarification():
    problem = {"query": "مساحت پارک", "fields": [{"concept": "مساحت", "aliases": ["area"], "unit": None}]}
    profiles = [{"dataset_id": "parks", "fields": ["area", "area_ha"]}]
    dictionary = {"fields": [
        {"layer": "parks", "name": "area", "aliases": ["مساحت"], "unit": "m2"},
        {"layer": "parks", "name": "area_ha", "aliases": ["مساحت"], "unit": "ha"},
    ]}
    result = bind_data(problem, profiles, dictionary)
    assert result.status == "clarification_required"
    assert result.bindings[0].field is None
    assert {item.unit for item in result.bindings[0].candidates} == {"m2", "ha"}


def test_field_binding_requires_evidence_and_keeps_unknown_unit_unknown():
    result = bind_data({"query": "area", "fields": [{"concept": "area"}]},
                       [{"dataset_id": "x", "fields": ["area"]}],
                       {"fields": [{"layer": "x", "name": "area", "aliases": ["area"],
                                    "enum_values": ["small", "large"], "feature_identity": True,
                                    "evidence": {"mapping_source": "survey dictionary"}}]})
    assert result.status == "bound"
    assert result.bindings[0].unit is None
    assert result.bindings[0].evidence
    assert result.bindings[0].enum_values == ("small", "large")
    assert result.bindings[0].feature_identity is True
    assert "mapping_source:survey dictionary" in result.bindings[0].evidence


def test_requested_unit_without_unit_evidence_requires_clarification():
    result = bind_data({"fields": [{"concept": "area", "unit": "ha"}]},
                       [{"dataset_id": "x", "fields": ["area"]}],
                       {"fields": [{"layer": "x", "name": "area", "aliases": ["area"],
                                    "unit": None}]})
    assert result.status == "clarification_required"
    assert result.bindings[0].field is None


def test_existing_postgis_semantic_candidates_adapt_without_guessing_units():
    dictionary = dictionary_from_semantic_context({"semantic_layers": {"پارک": [{
        "schema": "public", "table": "parks", "score": 0.8,
        "params": {"columns": ["area_m2"]},
    }]}})
    profile = {"dataset_id": "public.parks", "fields": ["area_m2"]}
    result = bind_data({"layers": [{"concept": "پارک"}]}, [profile], dictionary)
    assert result.status == "bound"
    assert result.layer_bindings[0].dataset_id == "public.parks"
    assert result.layer_bindings[0].candidates


def test_layer_concept_does_not_become_alias_for_every_column():
    dictionary = dictionary_from_semantic_context({"semantic_layers": {"پارک": [{
        "schema": "public", "table": "parks", "score": 1,
        "params": {"columns": ["id"]},
    }]}})
    result = bind_data({"fields": [{"concept": "پارک"}]},
                       [{"dataset_id": "public.parks", "fields": ["id"]}], dictionary)
    assert result.status == "clarification_required"
    assert result.bindings[0].field is None
