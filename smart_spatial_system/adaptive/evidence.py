"""Immutable evidence aggregation and deliberately narrow provider projection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .contracts import freeze
from .execution import fingerprint
from .providers import safe_provider_context

_PROVIDER_METRICS = frozenset({
    "feature_count", "missing_count", "null_count", "invalid_count", "valid_count",
    "duplicate_count", "input_feature_count", "output_feature_count", "unmatched_count",
    "precision", "coverage_fraction", "extent_area", "geometry_count", "batch_count",
})


@dataclass(frozen=True)
class EvidencePacket:
    observation_id: str
    run_id: str
    goal_revision: int
    plan_revision: int
    facts: tuple[Mapping[str, Any], ...]
    unknowns: tuple[str, ...]
    issue_classes: tuple[str, ...]
    metrics: Mapping[str, Any]
    affected_requirements: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    versions: Mapping[str, Any]

    def __post_init__(self):
        object.__setattr__(self, "facts", freeze(self.facts))
        object.__setattr__(self, "metrics", freeze(self.metrics))
        object.__setattr__(self, "versions", freeze(self.versions))


def build_evidence(run, assessments, profiles, affected_requirements=()):
    """Collect only bounded assessment metadata; never copy raw feature/profile data."""
    if not isinstance(run, Mapping) or not run.get("run_id"):
        raise ValueError("evidence requires a run id")
    metrics = {}
    unknowns, issues, refs, facts = [], [], [], []
    for index, assessment in enumerate(assessments):
        if not isinstance(assessment, Mapping):
            continue
        status = assessment.get("status")
        reason_codes = assessment.get("reason_codes", ())
        for reason in reason_codes:
            if isinstance(reason, str) and reason.replace("_", "").isalnum():
                issues.append(reason)
                if status in {"unknown", "inconclusive"}:
                    unknowns.append(reason)
        values = assessment.get("metrics", {})
        if isinstance(values, Mapping):
            for key, value in values.items():
                if key.replace("_", "").isalnum() and isinstance(value, (str, int, float, bool, type(None))):
                    metrics[key] = value
        ref = assessment.get("evidence_ref")
        if isinstance(ref, str) and ref and len(ref) < 200:
            refs.append(ref)
        safe_metrics = {
            key: value for key, value in (values.items() if isinstance(values, Mapping) else ())
            if key.replace("_", "").isalnum() and isinstance(value, (str, int, float, bool, type(None)))
        }
        facts.append({
            "observation_id": str(assessment.get("observation_id") or f"assessment-{index}"),
            "step_id": str(assessment.get("step_id") or "unknown_step"),
            "status": status if status in {"passed", "rejected", "unknown", "inconclusive"} else "unknown",
            "issue_classes": tuple(reason for reason in reason_codes if isinstance(reason, str)),
            "metrics": safe_metrics,
            "evidence_ref": ref if isinstance(ref, str) else None,
        })
    for index, profile in enumerate(profiles):
        if isinstance(profile, Mapping):
            safe_profile = {
                key: profile[key] for key in (
                    "feature_count", "missing_count", "null_count", "invalid_count",
                    "duplicate_count", "crs", "profile_mode", "coverage_status",
                ) if key in profile and isinstance(profile[key], (str, int, float, bool, type(None)))
            }
            facts.append({"profile_index": index, "profile_facts": safe_profile})
            if profile.get("crs") is None or profile.get("coordinate_reference_system") is None:
                unknowns.append("dataset_crs_unknown")
                issues.append("crs_unknown")
    obs_id = str(run.get("observation_id") or fingerprint({"run_id": run["run_id"], "issues": sorted(set(issues))}))
    return EvidencePacket(
        observation_id=obs_id,
        run_id=str(run["run_id"]),
        goal_revision=int(run.get("goal_revision", 1)),
        plan_revision=int(run.get("plan_revision", 1)),
        facts=tuple(facts),
        unknowns=tuple(sorted(set(unknowns))),
        issue_classes=tuple(sorted(set(issues))),
        metrics=metrics,
        affected_requirements=tuple(sorted(set(x for x in affected_requirements if isinstance(x, str)))),
        evidence_refs=tuple(sorted(set(refs))),
        versions={"goal_revision": int(run.get("goal_revision", 1)), "plan_revision": int(run.get("plan_revision", 1))},
    )


def provider_projection(packet: EvidencePacket) -> dict:
    """Project only provider schema-approved identifiers and measured scalars."""
    return safe_provider_context({
        "observation_id": packet.observation_id,
        "goal_revision": packet.goal_revision,
        "plan_revision": packet.plan_revision,
        "reason_codes": list(packet.issue_classes),
        "metrics": {key: value for key, value in packet.metrics.items()
                     if key in _PROVIDER_METRICS
                     and (value is None or isinstance(value, (str, int, float, bool)))},
        "affected_requirements": list(packet.affected_requirements),
    })
