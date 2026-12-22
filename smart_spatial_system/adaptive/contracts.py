"""Immutable product contracts, independent of transport and GIS runtime."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


class _FrozenDict(dict):
    """JSON-friendly immutable mapping that remains compatible with dataclasses.asdict."""

    def _immutable(self, *_args, **_kwargs):
        raise TypeError("immutable mapping")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable

    def __deepcopy__(self, memo):
        import copy

        return {copy.deepcopy(key, memo): copy.deepcopy(value, memo)
                for key, value in self.items()}


def freeze(value):
    if isinstance(value, Mapping):
        return _FrozenDict({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(freeze(v) for v in value)
    return value


@dataclass(frozen=True)
class Requirement:
    requirement_id: str
    text: str
    mandatory: bool = True
    constraints: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.requirement_id or not self.text:
            raise ValueError("requirement id and text required")
        object.__setattr__(self, "constraints", freeze(self.constraints))


@dataclass(frozen=True)
class GoalSpec:
    goal_id: str
    revision: int
    original_query: str
    requirements: tuple[Requirement, ...] = ()
    measurement: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.revision < 1 or not self.goal_id or not self.original_query.strip():
            raise ValueError("invalid goal")
        object.__setattr__(self, "requirements", tuple(self.requirements))
        object.__setattr__(self, "measurement", freeze(self.measurement))
        ids = [r.requirement_id for r in self.requirements]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate requirement id")


@dataclass(frozen=True)
class RunPolicy:
    max_patches: int = 3
    max_probes: int = 3
    max_retries: int = 2
    max_invocations: int = 20
    deadline_seconds: float = 300.0
    max_model_calls: int = 10
    max_provider_input_bytes: int = 65536
    max_artifact_storage_bytes: int = 256 * 1024 * 1024
    max_provider_cost: float | None = None
    worker_timeout_seconds: float = 300.0
    worker_memory_bytes: int = 4 * 1024**3
    worker_cpu_seconds: int = 120
    provider_data_policy: Mapping[str, Any] = field(default_factory=dict)
    provider_pricing: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    allow_partial: bool = False
    allowed_capabilities: tuple[str, ...] = ()

    def __post_init__(self):
        for name in (
            "max_patches",
            "max_probes",
            "max_retries",
            "max_invocations",
            "max_model_calls",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"invalid {name}")
        for name in ("deadline_seconds", "max_provider_cost", "worker_timeout_seconds"):
            value = getattr(self, name)
            if value is None and name == "max_provider_cost":
                continue
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(f"invalid {name}")
        for name in ("max_provider_input_bytes", "max_artifact_storage_bytes"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"invalid {name}")
        for name in ("worker_memory_bytes", "worker_cpu_seconds"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"invalid {name}")
        object.__setattr__(self, "allowed_capabilities", tuple(self.allowed_capabilities))
        object.__setattr__(self, "provider_data_policy", freeze(self.provider_data_policy))
        pricing = freeze(self.provider_pricing)
        for model, rates in pricing.items():
            if (not isinstance(model, str) or not model or not isinstance(rates, Mapping)
                    or not isinstance(rates.get("price_version"), str)
                    or not rates["price_version"]):
                raise ValueError("provider pricing requires model and price version")
            for key in ("input_usd_per_million", "output_usd_per_million"):
                value = rates.get(key)
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or value < 0):
                    raise ValueError("provider pricing rates must be finite and nonnegative")
        object.__setattr__(self, "provider_pricing", pricing)


@dataclass(frozen=True)
class EvidencePacket:
    observation_id: str
    step_id: str
    metrics: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, "metrics", freeze(self.metrics))


@dataclass(frozen=True)
class Assessment:
    outcome: str
    issues: tuple[str, ...] = ()

    def __post_init__(self):
        if self.outcome not in ("passed", "rejected", "inconclusive"):
            raise ValueError("invalid assessment outcome")
        object.__setattr__(self, "issues", tuple(self.issues))


@dataclass(frozen=True)
class DecisionRecord:
    action: str
    provider: str = "deterministic"
    model_version: str = ""
    probabilities: Mapping[str, float] = field(default_factory=dict)
    rationale: str = ""

    def __post_init__(self):
        object.__setattr__(self, "probabilities", freeze(self.probabilities))


@dataclass(frozen=True)
class PlanPatch:
    base_revision: int
    edits: tuple[Mapping[str, Any], ...]
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "edits", freeze(self.edits))
        object.__setattr__(self, "evidence_refs", tuple(self.evidence_refs))
