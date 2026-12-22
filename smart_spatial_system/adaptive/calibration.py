"""Split-safe provider evaluation and scoped calibration admission."""

from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class CalibrationReport:
    schema_version: int
    dataset_hash: str
    split: str
    locale: str
    model: str
    prompt_hash: str
    schema: str
    sample_count: int
    correct_count: int
    false_acceptances: int
    abstentions: int
    mean_latency_ms: float
    total_cost_usd: float | None
    threshold: float
    records_hash: str
    report_hash: str
    synthetic: bool = field(default=True, init=False)
    _verified: bool = field(default=False, init=False, repr=False, compare=False)


@dataclass(frozen=True)
class CalibrationProfile:
    profile_id: str
    scope: str = ""
    task: str = ""
    model: str = ""
    prompt_hash: str = ""
    schema: str = ""
    locale: str = ""
    dataset_hash: str = ""
    tuning_hash: str = ""
    holdout_hash: str = ""
    threshold: float = 1.0
    _verified: bool = field(default=False, init=False, repr=False, compare=False)

    def matches(self, request: Any) -> bool:
        return self.matches_for_model(request, getattr(request, "model", None))

    def matches_for_model(self, request: Any, model: str | None) -> bool:
        return self._verified and all(isinstance(value, str) and value for value in (
            self.profile_id, self.scope, self.task, self.model, self.prompt_hash,
            self.schema, self.locale, self.dataset_hash, self.tuning_hash, self.holdout_hash,
        )) and (self.task, self.model, self.schema, self.locale, self.scope) == (
            getattr(request, "task", None), model,
            getattr(request, "schema", None), getattr(request, "locale", None),
            getattr(request, "scope", None),
        )


def evaluate_provider(dataset: Mapping[str, Any], provider: Callable[[Mapping[str, Any]], Any], *,
                      model: str, prompt_hash: str, schema: str, threshold: float = 1.0) -> CalibrationReport:
    """Evaluate one declared split; never accepts a dataset assembled from model output."""
    if not isinstance(dataset, Mapping) or dataset.get("split") not in {"tuning", "holdout"}:
        raise ValueError("calibration requires a tuning or holdout split")
    dataset_hash = dataset.get("dataset_hash")
    cases = dataset.get("cases")
    if (not isinstance(dataset_hash, str) or len(dataset_hash) != 64
            or not isinstance(cases, list) or not cases
            or not all(isinstance(value, str) and value for value in
                       (model, prompt_hash, schema, dataset.get("locale")))):
        raise ValueError("calibration dataset or model identity is incomplete")
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("invalid decision threshold")
    records = []
    for case in cases:
        if not isinstance(case, Mapping) or not isinstance(case.get("request"), Mapping):
            raise ValueError("invalid calibration case")
        expected = case.get("expected")
        if not isinstance(expected, str) or not expected:
            raise ValueError("missing independent expected action")
        started = time.monotonic()
        result = provider(case["request"])
        elapsed = (time.monotonic() - started) * 1000
        if hasattr(result, "status"):
            result = {"status": result.status, "selected": result.selected,
                      "probabilities": dict(result.probabilities), "cost_usd": None}
        if not isinstance(result, Mapping):
            raise ValueError("provider returned an invalid result")
        latency = result.get("latency_ms", elapsed)
        cost = result.get("cost_usd")
        if (isinstance(latency, bool) or not isinstance(latency, (int, float))
                or not math.isfinite(latency) or latency < 0):
            raise ValueError("invalid provider latency")
        if cost is not None and (isinstance(cost, bool) or not isinstance(cost, (int, float))
                                 or not math.isfinite(cost) or cost < 0):
            raise ValueError("invalid provider cost")
        selected = result.get("selected")
        probabilities = result.get("probabilities", {})
        if not isinstance(probabilities, Mapping):
            raise ValueError("provider probabilities are missing")
        score = probabilities.get(selected) if selected is not None else None
        if score is not None and (isinstance(score, bool) or not isinstance(score, (int, float))
                                  or not math.isfinite(score) or not 0 <= score <= 1):
            raise ValueError("invalid selected-action probability")
        abstained = selected in {None, "ABSTAIN"} or result.get("status") != "ok"
        if score is None or score < threshold:
            abstained = True
        records.append({"expected": expected, "selected": selected, "abstained": abstained,
                        "correct": selected == expected and not abstained,
                        "false_acceptance": not abstained and selected != expected,
                        "latency_ms": float(latency), "cost_usd": cost})
    records_hash = _digest(records)
    body = {"schema_version": 1, "dataset_hash": dataset_hash, "split": dataset["split"],
            "locale": dataset["locale"], "model": model, "prompt_hash": prompt_hash,
            "schema": schema, "sample_count": len(records),
            "correct_count": sum(item["correct"] for item in records),
            "false_acceptances": sum(item["false_acceptance"] for item in records),
            "abstentions": sum(item["abstained"] for item in records),
            "mean_latency_ms": sum(item["latency_ms"] for item in records) / len(records),
            "total_cost_usd": (sum(item["cost_usd"] for item in records)
                               if all(item["cost_usd"] is not None for item in records) else None),
            "threshold": threshold, "records_hash": records_hash}
    return CalibrationReport(**body, report_hash=_digest(body))


def admit_profile(tuning: CalibrationReport, holdout: CalibrationReport, *, scope: str,
                  minimum_holdout: int = 30, max_false_acceptance_rate: float = 0.0,
                  task: str = "adaptive_next_action") -> CalibrationProfile:
    """Admit only matching real reports with adequate untouched holdout evidence."""
    if not isinstance(tuning, CalibrationReport) or not isinstance(holdout, CalibrationReport):
        raise ValueError("calibration reports must be verified report objects")
    if not isinstance(scope, str) or not scope.strip():
        raise ValueError("calibration scope is required")
    if (tuning.synthetic or holdout.synthetic or not tuning._verified or not holdout._verified):
        raise ValueError("synthetic calibration reports cannot be admitted")
    if tuning.split != "tuning" or holdout.split != "holdout":
        raise ValueError("tuning and holdout reports must use their assigned splits")
    identity = ("dataset_hash", "locale", "model", "prompt_hash", "schema")
    if any(getattr(tuning, key) != getattr(holdout, key) for key in identity):
        raise ValueError("calibration report identity mismatch")
    for report in (tuning, holdout):
        recorded = asdict(report)
        report_hash = recorded.pop("report_hash")
        if report_hash != _digest(recorded) or len(report.records_hash) != 64:
            raise ValueError("calibration report integrity check failed")
    if tuning.threshold != holdout.threshold:
        raise ValueError("tuning threshold differs from holdout verification")
    if (holdout.sample_count < minimum_holdout or minimum_holdout < 1
            or tuning.sample_count < 1):
        raise ValueError("insufficient calibration sample")
    if not 0 <= max_false_acceptance_rate <= 1:
        raise ValueError("invalid false acceptance limit")
    rate = holdout.false_acceptances / holdout.sample_count
    if rate > max_false_acceptance_rate:
        raise ValueError("holdout false acceptance limit exceeded")
    threshold = tuning.threshold
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("invalid tuning threshold")
    body = {"scope": scope, "task": task, "model": holdout.model,
            "prompt_hash": holdout.prompt_hash, "schema": holdout.schema,
            "locale": holdout.locale, "dataset_hash": holdout.dataset_hash,
            "tuning_hash": tuning.report_hash, "holdout_hash": holdout.report_hash,
            "threshold": threshold}
    profile = CalibrationProfile(profile_id="cal_" + _digest(body)[:24], **body)
    object.__setattr__(profile, "_verified", True)
    return profile


def select_threshold(tuning_reports: list[CalibrationReport], *,
                     max_false_acceptance_rate: float = 0.0) -> float:
    """Select the lowest-risk usable threshold from tuning reports only."""
    if not isinstance(tuning_reports, list) or not tuning_reports:
        raise ValueError("tuning reports are required")
    if any(not isinstance(report, CalibrationReport) or report.split != "tuning"
           or report.synthetic for report in tuning_reports):
        raise ValueError("only real tuning reports can select a threshold")
    identity = ("dataset_hash", "locale", "model", "prompt_hash", "schema")
    first = tuning_reports[0]
    if any(any(getattr(report, key) != getattr(first, key) for key in identity)
           for report in tuning_reports[1:]):
        raise ValueError("tuning reports do not share one evaluation identity")
    if not 0 <= max_false_acceptance_rate <= 1:
        raise ValueError("invalid false acceptance limit")
    eligible = [report for report in tuning_reports
                if report.false_acceptances / report.sample_count <= max_false_acceptance_rate]
    if not eligible:
        raise ValueError("no tuning threshold meets false acceptance limit")
    best = max(eligible, key=lambda report: (
        report.correct_count / report.sample_count, report.threshold
    ))
    return best.threshold
