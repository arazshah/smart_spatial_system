import pytest

from smart_spatial_system.adaptive.contracts import GoalSpec, Requirement


def test_goal_deeply_immutable():
    constraints = {"distance": 1000, "weights": [1, 2]}
    goal = GoalSpec("g", 1, "near", (Requirement("r", "distance", constraints=constraints),))
    constraints["distance"] = 2000
    assert goal.requirements[0].constraints["distance"] == 1000
    with pytest.raises(TypeError):
        goal.requirements[0].constraints["distance"] = 3000
    assert goal.requirements[0].constraints["weights"] == (1, 2)


def test_duplicate_requirements_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        GoalSpec("g", 1, "q", (Requirement("r", "one"), Requirement("r", "two")))


@pytest.mark.parametrize("bad", [-1, True, 1.5])
def test_invalid_policy_limits_rejected(bad):
    from smart_spatial_system.adaptive.contracts import RunPolicy

    with pytest.raises(ValueError):
        RunPolicy(max_invocations=bad)


@pytest.mark.parametrize("bad", [0, -1, True, float("nan"), float("inf"), "300"])
def test_deadline_must_be_finite_positive(bad):
    from smart_spatial_system.adaptive.contracts import RunPolicy

    with pytest.raises(ValueError):
        RunPolicy(deadline_seconds=bad)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("max_model_calls", -1),
        ("max_model_calls", True),
        ("max_provider_input_bytes", 0),
        ("max_provider_input_bytes", float("inf")),
        ("max_provider_cost", float("nan")),
        ("max_provider_cost", -1),
    ],
)
def test_provider_budget_validation(field, bad):
    from smart_spatial_system.adaptive.contracts import RunPolicy

    with pytest.raises(ValueError):
        RunPolicy(**{field: bad})


def test_policy_budget_snapshot_survives_reopen(tmp_path):
    from dataclasses import asdict

    from smart_spatial_system.adaptive.contracts import RunPolicy
    from smart_spatial_system.adaptive.store import SQLiteRunStore

    store = SQLiteRunStore(tmp_path / "runs.db", "a")
    original = asdict(
        RunPolicy(
            deadline_seconds=45,
            max_model_calls=2,
            max_provider_input_bytes=1024,
            max_provider_cost=0.1,
        )
    )
    run = store.create_run({"policy": original})
    original["max_model_calls"] = 999
    restored = SQLiteRunStore(tmp_path / "runs.db", "a").get_run(run["run_id"])
    assert restored["payload"]["policy"]["max_model_calls"] == 2
    assert restored["payload"]["policy"]["deadline_seconds"] == 45
    assert restored["payload"]["policy"]["max_provider_cost"] == 0.1
