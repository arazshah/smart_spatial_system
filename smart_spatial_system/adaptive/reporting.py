"""Result claims grounded in accepted artifacts and assessments."""


def compose_grounded_result(*, run_id, claims, unknowns, artifacts, assessments=()):
    if not isinstance(run_id, str) or not run_id:
        raise ValueError("run id required")
    accepted = set(artifacts)
    accepted_assessments = set(assessments)
    checked = []
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError("invalid claim")
        ref = claim.get("evidence_ref")
        assessment_ref = claim.get("assessment_ref")
        if (not ref or ref not in accepted or not assessment_ref
                or assessment_ref not in accepted_assessments
                or claim.get("assessment") != "passed"):
            raise ValueError("unsupported claim")
        if "value" in claim and (isinstance(claim["value"], bool) or not isinstance(claim["value"], (int, float)) or claim["value"] < 0):
            raise ValueError("unsupported numeric claim")
        if "denominator" in claim and (isinstance(claim.get("denominator"), bool) or not isinstance(claim.get("denominator"), int) or claim["denominator"] <= 0):
            raise ValueError("numeric claim has invalid denominator")
        if "value" in claim and "denominator" in claim and claim["value"] > claim["denominator"]:
            raise ValueError("unsupported numeric claim")
        checked.append({key: claim[key] for key in (
            "text", "value", "denominator", "unit", "evidence_ref", "assessment_ref"
        ) if key in claim})
    return {"run_id": run_id, "claims": checked, "unknowns": list(unknowns), "artifacts": sorted(accepted)}
