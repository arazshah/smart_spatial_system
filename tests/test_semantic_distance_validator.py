from smart_spatial_system.adaptive.validators.distance import validate_distance


def _feature(x, y, ident, distance=None):
    props = {"id": ident}
    if distance is not None:
        props["_nearest_distance"] = distance
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, y]}, "properties": props}


def test_positive_but_wrong_nearest_is_rejected():
    source = [_feature(0, 0, "s")]
    targets = [_feature(1, 0, "near"), _feature(5, 0, "far")]
    good = [_feature(0, 0, "s", 1)]
    wrong = [_feature(0, 0, "s", 5)]
    context = {"source": {"features": source}, "target": {"features": targets}, "output": {"features": good}, "k": 1}
    assert validate_distance(context).outcome == "passed"
    assert validate_distance({**context, "output": {"features": wrong}}).outcome == "rejected"


def test_tie_and_unmatched_are_explicit():
    source = [_feature(0, 0, "s")]
    targets = [_feature(1, 0, "left"), _feature(-1, 0, "right")]
    context = {"source": {"features": source}, "target": {"features": targets},
               "output": {"features": [_feature(0, 0, "s", 1)]}, "k": 1}
    assert validate_distance(context).outcome == "passed"
    assert validate_distance({**context, "output": {"features": []}, "max_distance": .5}).outcome == "passed"
    assert validate_distance({**context, "output": {"features": []}}).outcome == "rejected"


def test_k_two_requires_both_nearest_distances():
    source = [_feature(0, 0, "s")]
    targets = [_feature(1, 0, "a"), _feature(2, 0, "b"), _feature(9, 0, "c")]
    first, second = _feature(0, 0, "s", 1), _feature(0, 0, "s", 2)
    first["properties"]["_target_index"] = 0
    second["properties"]["_target_index"] = 1
    context = {"source": {"features": source}, "target": {"features": targets},
               "output": {"features": [first, second]}, "k": 2}
    assert validate_distance(context).outcome == "passed"
    wrong = _feature(0, 0, "s", 9)
    wrong["properties"]["_target_index"] = 2
    assert validate_distance({**context, "output": {"features": [first, wrong]}}).outcome == "rejected"


def test_k_two_rejects_repeated_target_identity():
    source = [_feature(0, 0, "s")]
    targets = [_feature(-1, 0, "left"), _feature(1, 0, "right")]
    repeated = [_feature(0, 0, "s", 1), _feature(0, 0, "s", 1)]
    for row in repeated:
        row["properties"]["_target_index"] = 0
    assert validate_distance({"source": {"features": source}, "target": {"features": targets},
                              "output": {"features": repeated}, "k": 2}).outcome == "rejected"


def test_forged_target_index_with_correct_number_is_rejected():
    source = [_feature(0, 0, "s")]
    targets = [_feature(1, 0, "near"), _feature(5, 0, "far")]
    output = _feature(0, 0, "s", 1)
    output["properties"]["_target_index"] = 1
    assert validate_distance({"source": {"features": source}, "target": {"features": targets},
                              "output": {"features": [output]}, "k": 1}).outcome == "rejected"


def test_duplicate_source_ids_and_changed_geometry_cannot_pass():
    source = [_feature(0, 0, "same"), _feature(4, 0, "same")]
    target = [_feature(1, 0, "t")]
    output = [_feature(0, 0, "same", 1)]
    context = {"source": {"features": source}, "target": {"features": target},
               "output": {"features": output}, "k": 1}
    assert validate_distance(context).outcome != "passed"
    context["source"]["features"] = source[:1]
    context["output"]["features"] = [_feature(100, 0, "same", 1)]
    assert validate_distance(context).outcome == "rejected"
