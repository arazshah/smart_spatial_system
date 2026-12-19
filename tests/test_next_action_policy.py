from smart_spatial_system.adaptive.decision_policy import choose_next_action


def test_valid_empty_and_missing_coverage_choose_different_actions():
    empty = choose_next_action({"status": "passed", "result_count": 0}, allow_partial=True)
    missing = choose_next_action({"status": "unknown", "reason_codes": ["coverage_unknown"]}, allow_partial=True)
    assert empty.action == "PARTIAL"
    assert missing.action == "ASK_USER"


def test_hard_failure_cannot_be_overridden_by_model_suggestion():
    decision = choose_next_action(
        {"status": "rejected", "reason_codes": ["permission_denied"]},
        model_suggestion="CONTINUE",
    )
    assert decision.action == "STOP"
    assert decision.provider == "deterministic"


def test_repairable_rejection_is_not_misclassified_as_hard_failure():
    decision = choose_next_action({"status": "rejected", "reason_codes": ["operation_failed"]})
    assert decision.action == "PATCH"


def test_model_suggestion_is_used_only_after_deterministic_checks():
    decision = choose_next_action(
        {"status": "needs_decision", "reason_codes": ["ambiguous_repair"]},
        model_suggestion="PATCH",
    )
    assert decision.action == "PATCH"
    assert decision.provider == "jev"
