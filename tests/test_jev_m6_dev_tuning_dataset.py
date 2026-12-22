"""Independent development/calibration/tuning scenarios are clean and reproducible."""

import json
from collections import Counter

from scripts.build_jev_m6_dev_tuning_v5 import SUPPORTED, build
from scripts.evaluate_jev_m6 import operation_preconditions
from smart_spatial_system.adaptive.evaluation import ALLOWED_OPS


def test_v5_development_calibration_and_tuning_are_independent_and_balanced():
    manifest = build()
    counts = Counter((row["split"], row["language"]) for row in manifest["scenarios"])

    assert counts == {
        ("development", "fa"): 42, ("development", "en"): 42,
        ("calibration", "fa"): 63, ("calibration", "en"): 63,
        ("tuning", "fa"): 63, ("tuning", "en"): 63,
    }
    assert not any(row["split"] == "holdout" for row in manifest["scenarios"])
    assert len({row["source_family"] for row in manifest["scenarios"]}) == len(manifest["scenarios"])
    for locale in ("fa", "en"):
        seen = set()
        for row in manifest["scenarios"]:
            if row["language"] != locale:
                continue
            query = " ".join(row["query"].casefold().split())
            assert query not in seen
            seen.add(query)


def test_v5_labels_follow_backend_operation_contract_not_model_output():
    manifest = build()
    assert SUPPORTED == set(ALLOWED_OPS)
    for row in manifest["scenarios"]:
        if row["expected"]["action"] == "answer":
            assert row["operation"] in ALLOWED_OPS
            assert row["label_basis"].startswith("operation is in the authoritative ALLOWED_OPS")
        elif row["expected"]["action"] == "unsupported":
            assert row["operation"] not in ALLOWED_OPS
            assert row["label_basis"].startswith("requested capability is not in the backend")
        else:
            assert row["expected"]["action"] == "ask_user"
            assert row["label_basis"]


def test_v5_every_supported_answer_has_operation_specific_backend_prerequisites():
    manifest = build()
    invalid = []
    for row in manifest["scenarios"]:
        if row["expected"]["action"] != "answer":
            continue
        result = operation_preconditions(row["operation"], row["input"])
        if result["status"] != "ready":
            invalid.append((row["id"], result["missing"]))
    assert invalid == []


def test_v6_holdout_split_is_independent_and_preserves_tuning_split_hash():
    from scripts.build_jev_m6_holdout_v6 import build

    manifest = build()
    assert manifest["tuning_split_hash"] == "6a5531adcdcad07372f916d4d013cc43705c8d1cd43b57cdc2c270c01e43525f"
    holdout = [row for row in manifest["scenarios"] if row["split"] == "holdout"]
    assert len(holdout) == 240
    assert Counter(row["language"] for row in holdout) == {"fa": 120, "en": 120}
    assert len({row["source_family"] for row in holdout}) == len(holdout)
    assert all(operation_preconditions(row["operation"], row["input"])["status"] == "ready"
               for row in holdout if row["expected"]["action"] == "answer")


def test_v5_proceed_distance_has_both_sources_and_compatible_units():
    manifest = build()
    distances = [row for row in manifest["scenarios"]
                 if row["expected"]["action"] == "answer"
                 and row["operation"] in {"distance_to", "nearest_neighbor", "filter_by_distance"}]

    assert distances
    for row in distances:
        assert row["input"]["source"]["crs"] == "EPSG:32639"
        assert row["input"]["target"]["crs"] == "EPSG:32639"
        assert row["input"]["distance_unit"] == "metres"


def test_v5_does_not_reuse_any_v4_holdout_text():
    manifest = build()
    v4 = json.loads(open("tests/fixtures/backend_intelligence/m6-fresh-holdout-v4.json",
                         encoding="utf-8").read())
    old = {" ".join(row["query"].casefold().split()) for row in v4["scenarios"]}
    current = {" ".join(row["query"].casefold().split()) for row in manifest["scenarios"]}
    assert not old.intersection(current)
