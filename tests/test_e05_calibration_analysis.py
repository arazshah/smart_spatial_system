from scripts.analyze_jev_m6_calibration import (
    apply_temperature,
    fit_isotonic,
    fit_temperature,
    select_zero_fa_threshold,
)


def test_temperature_fit_uses_only_calibration_labels_and_improves_overconfidence():
    rows = [
        {"probabilities": {"PROCEED": 0.9, "ASK_USER": 0.1}, "expected": "ASK_USER"},
        {"probabilities": {"PROCEED": 0.8, "ASK_USER": 0.2}, "expected": "ASK_USER"},
        {"probabilities": {"PROCEED": 0.2, "ASK_USER": 0.8}, "expected": "ASK_USER"},
    ]
    temperature = fit_temperature(rows)
    assert temperature > 1
    calibrated = apply_temperature(rows[0]["probabilities"], temperature)
    assert calibrated["ASK_USER"] > rows[0]["probabilities"]["ASK_USER"]


def test_isotonic_fit_and_apply_are_bounded_and_normalized():
    rows = [
        {"probabilities": {"PROCEED": p, "ASK_USER": 1 - p}, "expected": label}
        for p, label in ((0.1, "ASK_USER"), (0.3, "ASK_USER"),
                         (0.7, "PROCEED"), (0.9, "PROCEED"))
    ]
    maps = fit_isotonic(rows)
    assert set(maps) == {"PROCEED", "ASK_USER", "UNSUPPORTED", "ABSTAIN"}
    output = apply_temperature(rows[0]["probabilities"], 1, isotonic=maps)
    assert abs(sum(output.values()) - 1) < 1e-12
    assert all(0 <= value <= 1 for value in output.values())


def test_zero_fa_threshold_maximizes_correct_decisions_then_coverage():
    probabilities = {
        "a": {"PROCEED": 0.9, "ASK_USER": 0.1},
        "b": {"PROCEED": 0.7, "ASK_USER": 0.3},
        "c": {"PROCEED": 0.6, "ASK_USER": 0.4},
    }
    rows = [
        {"id": "a", "expected": "PROCEED"},
        {"id": "b", "expected": "ASK_USER"},
        {"id": "c", "expected": "PROCEED"},
    ]
    threshold, status = select_zero_fa_threshold(rows, probabilities)
    assert threshold == 0.71
    assert status == "selected_tuning_zero_fa"


def test_zero_fa_threshold_reports_when_no_threshold_can_abstain_certain_false_accept():
    rows = [{"id": "x", "expected": "ASK_USER"}]
    threshold, status = select_zero_fa_threshold(
        rows, {"x": {"PROCEED": 1.0, "ASK_USER": 0.0}}
    )
    assert threshold == 1.0
    assert status == "no_zero_fa_threshold"
