"""Typed, revision-checked clarification primitives."""

from copy import deepcopy


def build_question(ambiguity, problem):
    slot = ambiguity.get("slot")
    requirement_id = ambiguity.get("requirement_id")
    if not isinstance(slot, str) or not slot or not isinstance(requirement_id, str) or not requirement_id:
        raise ValueError("question must identify a slot and requirement")
    return {"question_id": f"{problem['goal_id']}:{problem['revision']}:{slot}",
            "slot": slot, "requirement_id": requirement_id,
            "expected_revision": problem["revision"]}


def apply_answer(question, revision, answer, problem):
    if revision != question["expected_revision"] or revision != problem["revision"]:
        raise ValueError("stale clarification answer")
    if not isinstance(answer, dict) or "value" not in answer:
        raise ValueError("typed answer value required")
    if answer.get("unit") not in (None, question["slot"]):
        raise ValueError("answer unit does not match target slot")
    result = deepcopy(problem)
    slots = dict(result.get("slots", {}))
    slots[question["slot"]] = answer["value"]
    result["slots"] = slots
    result["revision"] += 1
    return result
