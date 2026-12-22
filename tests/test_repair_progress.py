from smart_spatial_system.adaptive.repair import assess_patch


def test_plan_hash_changes_without_issue_progress_stop():
    result = assess_patch(
        {"goal_revision": 1},
        {"hash": "old", "issues": ["missing_crs"]},
        {"hash": "new", "issues": ["missing_crs"], "goal_revision": 1},
        {"issue_classes": ["missing_crs"]},
    )
    assert result.action == "STOP"
    assert result.reason == "no_issue_progress"


def test_repair_that_resolves_issue_and_preserves_goal_may_continue():
    result = assess_patch(
        {"goal_revision": 1},
        {"issues": ["missing_crs"]},
        {"issues": [], "goal_revision": 1},
        {"issue_classes": ["missing_crs"]},
    )
    assert result.action == "CONTINUE"
