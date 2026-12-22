from smart_spatial_system.adaptive.validators.ranking import (
    validate_ranking,
    validate_scoring,
    weight_sensitivity,
)


def _row(ident, score):
    return {"type": "Feature", "geometry": None, "properties": {"id": ident, "score": score}}


def test_missing_risk_never_becomes_safe_or_top_rank():
    source = [_row("known", 80), _row("missing", None)]
    context = {"source": {"features": source}, "output": {"features": source},
               "score_field": "score", "descending": True, "missing_policy": "last"}
    assert validate_ranking(context).outcome == "passed"
    assert validate_ranking({**context, "output": {"features": source[::-1]}}).outcome == "rejected"


def test_tie_is_stable_and_negative_weight_is_rejected():
    source = [_row("a", 5), _row("b", 5)]
    context = {"source": {"features": source}, "output": {"features": source},
               "score_field": "score", "descending": True, "missing_policy": "last"}
    assert validate_ranking(context).outcome == "passed"
    assert validate_ranking({**context, "output": {"features": source[::-1]}}).outcome == "rejected"
    assert validate_ranking({**context, "weights": {"risk": -1}}).outcome == "rejected"


def test_missing_ids_do_not_hide_wrong_order():
    source = [_row("a", 10), _row("b", 5)]
    for row in source:
        row["properties"].pop("id")
    context = {"source": {"features": source}, "output": {"features": source[::-1]},
               "score_field": "score", "descending": True, "missing_policy": "last"}
    assert validate_ranking(context).outcome == "rejected"


def test_scoring_formula_detects_wrong_weighted_value():
    source = [{"type": "Feature", "geometry": None, "properties": {"benefit": .8, "risk": .2}}]
    spec = {"factors": [{"field": "benefit", "type": "direct", "weight": 3},
                         {"field": "risk", "type": "inverse_numeric", "weight": 1}],
            "scale": 100, "normalize_weights": True}
    correct = [{"type": "Feature", "geometry": None, "properties": {"benefit": .8, "risk": .2, "score": 80}}]
    context = {"source": {"features": source}, "output": {"features": correct}, "scoring_spec": spec}
    assert validate_scoring(context).outcome == "passed"
    wrong = [{"type": "Feature", "geometry": None, "properties": {"benefit": .8, "risk": .2, "score": 95}}]
    assert validate_scoring({**context, "output": {"features": wrong}}).outcome == "rejected"


def test_score_output_cannot_swap_source_properties_or_geometry():
    source = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]},
               "properties": {"id": "a", "benefit": .5}}]
    spec = {"factors": [{"field": "benefit", "type": "direct", "weight": 1}]}
    output = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [1, 0]},
               "properties": {"id": "b", "benefit": .5, "score": 50}}]
    assert validate_scoring({"source": {"features": source}, "output": {"features": output},
                             "scoring_spec": spec}).outcome == "rejected"


def test_rank_numbers_must_match_positions():
    source = [_row("a", 10), _row("b", 5)]
    output = [{**row, "properties": {**row["properties"], "rank": 999}} for row in source]
    assert validate_ranking({"source": {"features": source}, "output": {"features": output},
                             "score_field": "score", "missing_policy": "last"}).outcome == "rejected"


def test_weight_range_sensitivity_and_zero_domain_are_explicit():
    scores = {"a": (.9, .1), "b": (.1, .9)}
    report = weight_sensitivity(scores, {"benefit": (1, 3), "risk": (1, 3)})
    assert report["status"] == "sensitive"
    assert report["possible_winners"] == ["a", "b"]
    assert weight_sensitivity(scores, {"benefit": (0, 0), "risk": (0, 0)})["status"] == "inconclusive"


def test_all_missing_scores_cannot_certify_best_option():
    rows = [_row("a", None), _row("b", None)]
    assert validate_ranking({"source": {"features": rows}, "output": {"features": rows},
                             "score_field": "score", "missing_policy": "last"}).outcome == "inconclusive"


def test_runtime_scoring_marks_sensitive_weights_inconclusive():
    source = [_row("a", None), _row("b", None)]
    source[0]["properties"].update(benefit=.9, risk=.1)
    source[1]["properties"].update(benefit=.1, risk=.9)
    spec = {"factors": [{"field": "benefit", "type": "direct", "weight": 1},
                         {"field": "risk", "type": "direct", "weight": 1}],
            "weight_ranges": {"benefit": [1, 3], "risk": [1, 3]}}
    output = [{**row, "properties": {**row["properties"], "score": 50}} for row in source]
    assert validate_scoring({"source": {"features": source}, "output": {"features": output},
                             "scoring_spec": spec}).outcome == "inconclusive"
