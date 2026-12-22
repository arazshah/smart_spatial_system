import pytest

from smart_spatial_system.adaptive.dialogue import apply_answer, build_question


def test_answer_updates_only_target_slot_with_revision_check():
    problem = {"goal_id": "g", "revision": 2, "slots": {"area_unit": None, "region": "x"}}
    question = build_question({"slot": "area_unit", "requirement_id": "area"}, problem)
    amendment = apply_answer(question, 2, {"value": "hectare", "unit": "area_unit"}, problem)
    assert amendment["slots"] == {"area_unit": "hectare", "region": "x"}
    assert amendment["revision"] == 3


def test_stale_answer_is_rejected():
    problem = {"goal_id": "g", "revision": 3, "slots": {"area_unit": None}}
    q = build_question({"slot": "area_unit", "requirement_id": "area"}, problem)
    with pytest.raises(ValueError, match="stale"):
        apply_answer(q, 2, {"value": "ha"}, problem)
