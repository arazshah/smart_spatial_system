"""Fit calibration methods on calibration split and compare on tuning split."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

LABELS = ("PROCEED", "ASK_USER", "UNSUPPORTED", "ABSTAIN")


def _softmax(probabilities: dict[str, float], temperature: float) -> dict[str, float]:
    logits = {label: math.log(max(1e-12, probabilities.get(label, 0.0))) / temperature
              for label in LABELS}
    maximum = max(logits.values())
    weights = {label: math.exp(value - maximum) for label, value in logits.items()}
    total = sum(weights.values())
    return {label: weights[label] / total for label in LABELS}


def fit_temperature(records: list[dict[str, Any]]) -> float:
    """Grid-search multiclass NLL temperature using calibration records only."""
    if not records:
        raise ValueError("calibration records are required")
    best = (float("inf"), 1.0)
    for step in range(10, 301):
        temperature = step / 100
        losses = []
        for row in records:
            calibrated = _softmax(row.get("probabilities", {}), temperature)
            losses.append(-math.log(max(1e-12, calibrated.get(row["expected"], 0))))
        candidate = (sum(losses) / len(losses), temperature)
        if candidate < best:
            best = candidate
    return best[1]


def _pava(points: list[tuple[float, int]]) -> list[tuple[float, float]]:
    if not points:
        return [(0.0, 0.0), (1.0, 1.0)]
    ordered = sorted(points)
    blocks: list[list[float]] = []
    for probability, target in ordered:
        blocks.append([probability, probability, float(target), 1.0])
        while len(blocks) > 1:
            left, right = blocks[-2:]
            if left[2] / left[3] <= right[2] / right[3]:
                break
            blocks[-2:] = [[left[0], right[1], left[2] + right[2], left[3] + right[3]]]
    return [(block[0], block[2] / block[3]) for block in blocks] + [(float("inf"), 1.0)]


def fit_isotonic(records: list[dict[str, Any]]) -> dict[str, list[tuple[float, float]]]:
    if not records:
        raise ValueError("calibration records are required")
    return {
        label: _pava([(float(row.get("probabilities", {}).get(label, 0.0)),
                       int(row["expected"] == label)) for row in records])
        for label in LABELS
    }


def apply_temperature(probabilities: dict[str, float], temperature: float, *,
                      isotonic: dict[str, list[tuple[float, float]]] | None = None
                      ) -> dict[str, float]:
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be finite and positive")
    calibrated = _softmax(probabilities, temperature)
    if isotonic is None:
        return calibrated
    mapped = {}
    for label in LABELS:
        value = calibrated[label]
        knots = isotonic[label]
        chosen = knots[0][1]
        for boundary, estimate in knots:
            if value <= boundary:
                chosen = estimate
                break
            chosen = estimate
        mapped[label] = chosen
    total = sum(mapped.values())
    return ({label: mapped[label] / total for label in LABELS} if total
            else {label: 1 / len(LABELS) for label in LABELS})


def _records(report: dict[str, Any], locale: str) -> list[dict[str, Any]]:
    return [row for row in report.get("records", {}).get(locale, []) if row.get("status") == "ok"]


def _metrics(records: list[dict[str, Any]], *, threshold: float,
             transformed: dict[str, dict[str, float]] | None = None) -> dict[str, Any]:
    outcomes = []
    brier = []
    for row in records:
        probabilities = (transformed or {}).get(row["id"], row.get("probabilities", {}))
        selected = max(LABELS, key=lambda label: probabilities.get(label, 0.0))
        confidence = probabilities.get(selected, 0.0)
        abstained = selected == "ABSTAIN" or confidence < threshold
        predicted = "ABSTAIN" if abstained else selected
        outcome = {"expected": row["expected"], "predicted": predicted,
                   "abstained": abstained,
                   "correct": not abstained and selected == row["expected"],
                   "false_acceptance": not abstained and selected == "PROCEED"
                   and row["expected"] != "PROCEED"}
        outcomes.append(outcome)
        brier.append(sum((probabilities.get(label, 0.0)
                          - float(row["expected"] == label)) ** 2 for label in LABELS))
    positive = sum(row["expected"] == "PROCEED" and row["predicted"] == "PROCEED"
                   for row in outcomes)
    false_accept = sum(row["false_acceptance"] for row in outcomes)
    total_positive = sum(row["expected"] == "PROCEED" for row in outcomes)
    total_nonpositive = sum(row["expected"] != "PROCEED" for row in outcomes)
    covered = sum(not row["abstained"] for row in outcomes)
    return {"sample_count": len(records), "correct": sum(row["correct"] for row in outcomes),
            "false_acceptances": false_accept,
            "proceed_precision": positive / (positive + false_accept) if positive + false_accept else None,
            "proceed_recall": positive / total_positive if total_positive else None,
            "far": false_accept / total_nonpositive if total_nonpositive else None,
            "coverage": covered / len(outcomes) if outcomes else None,
            "abstention_rate": 1 - covered / len(outcomes) if outcomes else None,
            "multiclass_brier": sum(brier) / len(brier) if brier else None,
            "threshold": threshold}


def select_zero_fa_threshold(
        records: list[dict[str, Any]], probabilities: dict[str, dict[str, float]]) -> tuple[float, str]:
    """Select best tuning threshold under observed zero FAR, then maximize coverage."""
    candidates = [index / 100 for index in range(101)]
    eligible = []
    transformed = {row["id"]: probabilities[row["id"]] for row in records}
    for threshold in candidates:
        metrics = _metrics(records, threshold=threshold, transformed=transformed)
        if metrics["false_acceptances"] == 0:
            eligible.append((metrics["correct"], metrics["coverage"], -threshold, threshold))
    return (max(eligible)[3], "selected_tuning_zero_fa") if eligible else (1.0, "no_zero_fa_threshold")


def analyze(calibration_path: Path, tuning_path: Path, output_path: Path) -> dict[str, Any]:
    calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
    tuning = json.loads(tuning_path.read_text(encoding="utf-8"))
    if (calibration.get("split") != "calibration" or tuning.get("split") != "tuning"
            or calibration.get("dataset_hash") != tuning.get("dataset_hash")
            or calibration.get("prompt_hash") != tuning.get("prompt_hash")
            or calibration.get("model") != tuning.get("model")):
        raise ValueError("calibration/tuning report identity mismatch")
    result: dict[str, Any] = {
        "schema_version": 1, "calibration_report": str(calibration_path),
        "tuning_report": str(tuning_path), "dataset_hash": calibration["dataset_hash"],
        "prompt_hash": calibration["prompt_hash"], "model": calibration["model"],
        "method_fit_split": "calibration", "method_evaluation_split": "tuning",
        "locales": {},
    }
    for locale in ("fa", "en"):
        calibration_rows = _records(calibration, locale)
        tuning_rows = _records(tuning, locale)
        temperature = fit_temperature(calibration_rows)
        temperature_calibration = [
            {"expected": row["expected"],
             "probabilities": apply_temperature(row["probabilities"], temperature)}
            for row in calibration_rows
        ]
        isotonic = fit_isotonic(temperature_calibration)
        methods = {"raw": (1.0, None), "temperature": (temperature, None),
                   "temperature_then_isotonic": (temperature, isotonic)}
        locale_result = {}
        for name, (temp, mapping) in methods.items():
            transformed = {row["id"]: apply_temperature(row["probabilities"], temp,
                                                         isotonic=mapping)
                           for row in tuning_rows}
            no_threshold = _metrics(tuning_rows, threshold=0.0, transformed=transformed)
            threshold, threshold_status = select_zero_fa_threshold(tuning_rows, transformed)
            threshold_metrics = _metrics(tuning_rows, threshold=threshold, transformed=transformed)
            locale_result[name] = {"temperature": temp, "raw_or_calibrated": no_threshold,
                                   "thresholded": threshold_metrics,
                                   "threshold_selection": threshold_status}
        result["locales"][locale] = locale_result
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--tuning", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(args.calibration, args.tuning, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
