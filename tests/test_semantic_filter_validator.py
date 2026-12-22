from smart_spatial_system.adaptive.validators.filtering import validate_filter


def _fc(values):
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [i, 0]},
         "properties": {"value": value}} for i, value in enumerate(values)]}


def test_wrong_extra_and_missing_features_are_rejected():
    source = _fc([5, 15, 20, None])
    where = {"field": "value", "op": "gt", "value": 10}
    assert validate_filter({"source": source, "output": _fc([5, 15, 20]), "where": where}).outcome == "rejected"
    assert validate_filter({"source": source, "output": _fc([15]), "where": where}).outcome == "rejected"
    expected = {"type": "FeatureCollection", "features": source["features"][1:3]}
    assert validate_filter({"source": source, "output": expected, "where": where}).outcome == "passed"


def test_compound_null_and_empty_are_checked():
    source = _fc([None, 5])
    where = {"and": [{"field": "value", "op": "is_null", "value": True},
                     {"not": {"field": "value", "op": "gt", "value": 10}}]}
    assert validate_filter({"source": source, "output": {"features": [source["features"][0]]}, "where": where}).outcome == "passed"
    assert validate_filter({"source": source, "output": {"features": []}, "where": where}).outcome == "rejected"


def test_source_fields_named_like_filter_metadata_are_preserved():
    source = _fc([15])
    source["features"][0]["properties"].update({"_source_index": "user-value", "_filter_status": "original"})
    output = {"features": [{**source["features"][0], "properties": {
        **source["features"][0]["properties"], "_source_index": 0}}]}
    assert validate_filter({"source": source, "output": output,
                            "where": {"field": "value", "op": "gt", "value": 10}}).outcome == "rejected"
