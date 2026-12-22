"""Deterministic next-action policy; provider suggestions are advisory only."""

from __future__ import annotations

from .contracts import DecisionRecord

_HARD_FAILURES = {
    "permission_denied", "invalid_input", "invalid_output_or_storage", "input_resolution_failed",
    "snapshot_or_capability_changed", "dataset_batch_integrity_failure", "runtime_version_changed",
    "policy_changed", "capability_not_allowed", "dataset_reference_invalid",
    "cross_scope_access_denied", "provider_cost_unverifiable", "unsupported_operation",
}


def choose_next_action(assessment, *, allow_partial=False, model_suggestion=None):
    if not isinstance(assessment, dict):
        return DecisionRecord("STOP", rationale="assessment_missing")
    reasons = tuple(x for x in assessment.get("reason_codes", ()) if isinstance(x, str))
    if any(code in _HARD_FAILURES for code in reasons):
        return DecisionRecord("STOP", rationale=reasons[0])
    status = assessment.get("status")
    if status == "passed":
        if assessment.get("result_count", 1) == 0:
            return DecisionRecord("PARTIAL" if allow_partial else "STOP", rationale="valid_empty_result")
        return DecisionRecord("CONTINUE", rationale="assessment_passed")
    if status in {"unknown", "inconclusive"}:
        return DecisionRecord("ASK_USER", rationale=reasons[0] if reasons else "evidence_incomplete")
    if status == "rejected":
        return DecisionRecord("PATCH", rationale=reasons[0] if reasons else "assessment_rejected")
    if status == "needs_decision":
        # A provider may only advise on the bounded repair branch. It cannot
        # assert that a GIS operation is safe to run or authorize partial output.
        # Those transitions require a fresh deterministic assessment.
        allowed = {"PATCH", "ASK_USER", "STOP"}
        if model_suggestion in allowed:
            return DecisionRecord(model_suggestion, provider="model", rationale="bounded_model_suggestion")
        return DecisionRecord("ASK_USER", rationale="model_abstained_or_invalid")
    return DecisionRecord("STOP", rationale="unrecognized_assessment")
