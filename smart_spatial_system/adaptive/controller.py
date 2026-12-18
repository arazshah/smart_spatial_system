"""Bounded, durable product control around the existing spatial DAG runtime.

No network/SQL/code generation is executed here. The first rollout accepts
materialized vector inputs and certified pure vector operations only.
"""

from __future__ import annotations

import dataclasses
import fcntl
import inspect
import json
import os
import re
import time
import uuid
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path

from orchestrator.planning.dag_executor import _topological_order
from orchestrator.planning.llm_spec_generator import query_spec_from_dict, query_spec_to_dict
from orchestrator.planning.planner import DeterministicPlanner, PlannerConfig
from orchestrator.planning.spec import QuerySpec

from .contracts import GoalSpec, Requirement, RunPolicy
from .evaluation import (
    ALLOWED_OPS,
    evaluate_inputs,
    evaluate_output,
    features,
    goal_coverage,
    validate_goal_plan,
)
from .execution import PrivateArtifactStore, StepExecutionPort, canonical, fingerprint, json_value
from .goals import resolve_intent
from .intent import interpret_request
from .store import ConflictError

TERMINAL_STATES = frozenset({"succeeded", "partially_succeeded", "failed", "blocked", "cancelled"})
_SEMANTIC_PARAMS = frozenset(
    {
        "where",
        "threshold",
        "max_distance",
        "max_distance_m",
        "distance_m",
        "scoring_spec",
        "factors",
        "limit",
        "k",
        "descending",
        "predicate",
    }
)


def _plain(value):
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    return json_value(value)


def _spec(value):
    return value if isinstance(value, QuerySpec) else query_spec_from_dict(value)


def _normalize_goal(query, goal):
    if goal is None:
        goal = {
            "goal_id": fingerprint(query),
            "revision": 1,
            "original_query": query,
            "requirements": [{"requirement_id": "analysis", "text": query, "mandatory": True}],
            "measurement": {},
        }
        if any(term in query.lower() for term in ("walking", "پیاده", "زمان سفر", "driving")):
            goal["measurement"] = {"method": "walking"}
    goal = _plain(goal)
    if not isinstance(goal, dict) or goal.get("original_query", query) != query:
        raise ValueError("Goal must preserve original query")
    goal.setdefault("original_query", query)
    goal.setdefault("goal_id", fingerprint(query))
    goal.setdefault("revision", 1)
    goal.setdefault(
        "requirements", [{"requirement_id": "analysis", "text": query, "mandatory": True}]
    )
    goal.setdefault("measurement", {})
    if not isinstance(goal["requirements"], list) or not goal["requirements"]:
        raise ValueError("Goal requirements are required")
    ids = [r.get("requirement_id") for r in goal["requirements"]]
    if None in ids or len(ids) != len(set(ids)):
        raise ValueError("Goal requirements need unique identifiers")
    canonical(goal)
    return goal


def _problem_from_goal(goal):
    from .problem_contracts import ProblemContract, RequirementContract

    raw = goal.get("problem_contract")
    if raw:
        return ProblemContract(
            raw["schema_version"], raw["goal_id"], raw["revision"], raw["original_query"],
            tuple(RequirementContract(**item) for item in raw["requirements"]),
            tuple(raw.get("assumptions", ())), tuple(raw.get("ambiguities", ())),
            tuple(raw.get("requested_outputs", ())),
        )
    query = goal["original_query"]
    reqs = tuple(RequirementContract(
        id=item["requirement_id"], source_span=(0, len(query)), subject="declared_output",
        predicate=item["text"], unit=None, method=None, mandatory=item.get("mandatory", True),
    ) for item in goal["requirements"])
    return ProblemContract(1, goal["goal_id"], goal["revision"], query, reqs)


def _simple_filter_spec(problem, query):
    if len(problem.requirements) != 1:
        return None
    requirement = problem.requirements[0]
    match = re.fullmatch(r"\s*([\w\u200c]+)\s+(gt|gte|lt|lte)\s+([-+]?\d+(?:\.\d+)?)\s*", requirement.predicate)
    if not match or requirement.method != "filter_attribute":
        return None
    field, operator, value = match.groups()
    return {
        "raw_query": query,
        "goal": "filter_vectors",
        "entities": [{"ref": requirement.subject, "kind": "vector"}],
        "operations": [{
            "op": "filter_attribute", "inputs": {"vector": requirement.subject},
            "params": {"where": {"field": field, "op": operator, "value": float(value)}},
            "output": "filtered",
        }],
        "outputs": [{"kind": "vector", "source": "filtered"}],
    }


class AdaptiveRunService:
    def __init__(
        self,
        store,
        registry,
        artifact_root,
        context_id,
        policy=None,
        decision_provider=None,
        planning_provider=None,
        data_context=None,
    ):
        if not context_id or store.context_id != context_id:
            raise ValueError("Trusted context must match store")
        self.store = store
        self.context_id = context_id
        self.policy = policy or RunPolicy()
        self.port = StepExecutionPort(registry)
        self.artifacts = PrivateArtifactStore(
            artifact_root,
            context_id=store.context_id,
            max_storage_bytes=self.policy.max_artifact_storage_bytes,
        )
        from .context import DataContextService

        self.data_context = data_context or DataContextService()
        self.decision_provider = decision_provider
        self.planning_provider = planning_provider
        self._owner = "adaptive:" + context_id
        self._lock_path = Path(str(store.path) + ".adaptive-runner.lock")

    @contextmanager
    def _runner_lock(self):
        with self._lock_path.open("a+b") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)

    def submit(self, query, inputs, goal=None, query_spec=None, idempotency_key=None):
        supplied_spec = query_spec is not None
        if not isinstance(query, str) or not query.strip() or not isinstance(inputs, dict):
            raise ValueError("A query and named vector inputs are required")
        if self.data_context is not None:
            inputs = self.data_context.resolve(inputs)
        for name, value in inputs.items():
            if (
                not isinstance(name, str)
                or not name
                or name.startswith("$")
                or features(value) is None
            ):
                raise ValueError("Only named, materialized vector inputs are supported")
        self._check_payload(
            {
                "query": query,
                "inputs": inputs,
                "goal": _plain(goal),
                "query_spec": _plain(query_spec),
            }
        )
        manifest = self.artifacts.put(inputs)
        candidate = None
        if query_spec is None and goal is None:
            candidate, _ = resolve_intent(query, inputs)
            if candidate is not None:
                query_spec = candidate
        if query_spec is None and goal is None and candidate is None and self.planning_provider is None:
            parsed = interpret_request(query, self.data_context.profile(inputs))
            if not parsed.ambiguities and all(not item.unresolved_slots for item in parsed.requirements):
                candidate = _simple_filter_spec(parsed, query)
                query_spec = candidate
        spec = query_spec_to_dict(_spec(query_spec)) if query_spec is not None else None
        normalized_goal = _normalize_goal(query, goal)
        problem = interpret_request(query, self.data_context.profile(inputs)) if goal is None else None
        if goal is None and (not supplied_spec or not problem.ambiguities):
            normalized_goal["problem_contract"] = _plain(problem)
            normalized_goal["requirements"] = [
                {
                    "requirement_id": requirement.id,
                    "text": requirement.source_text,
                    "mandatory": requirement.mandatory,
                    "constraints": {},
                    "predicate": requirement.predicate,
                    "method": requirement.method,
                    "unresolved_slots": list(requirement.unresolved_slots),
                }
                for requirement in problem.requirements
            ]
            normalized_goal["interpretation_ambiguities"] = list(problem.ambiguities)
        elif goal is None and spec is not None:
            generic_match = re.fullmatch(r"\s*filter\s+([\w\u200c]+)\s*", query, re.IGNORECASE)
            generic_filter = bool(generic_match and generic_match.group(1) in inputs and
                                  len(spec.get("operations") or []) == 1 and
                                  len(spec.get("outputs") or []) == 1 and
                                  spec["operations"][0]["op"] == "filter_attribute" and
                                  generic_match.group(1) in spec["operations"][0].get("inputs", {}).values() and
                                  spec["outputs"][0]["source"] == spec["operations"][0]["output"])
            if problem.ambiguities and not generic_filter:
                normalized_goal["problem_contract"] = _plain(problem)
                normalized_goal["interpretation_ambiguities"] = list(problem.ambiguities)
                normalized_goal["requirements"] = [
                    {"requirement_id": item.id, "text": item.source_text,
                     "mandatory": item.mandatory, "constraints": {},
                     "predicate": item.predicate, "method": item.method,
                     "unresolved_slots": list(item.unresolved_slots)}
                    for item in problem.requirements]
            else:
                normalized_goal["requirements"] = [
                {"requirement_id": "output_" + str(index), "text": query,
                 "mandatory": True,
                 "constraints": {"output_source": out["source"], "output_kind": out["kind"],
                                 **({"where": producer["params"]["where"],
                                     "operation": "filter_attribute"}
                                    if (producer := next((op for op in spec["operations"]
                                         if op["output"] == out["source"]), None))
                                    and producer["op"] == "filter_attribute"
                                    and "where" in producer.get("params", {}) else {})}}
                for index, out in enumerate(spec.get("outputs") or [])
                ]
        payload = {
            "query": query,
            "inputs": manifest,
            "goal": normalized_goal,
            "goal_origin": "user" if goal is not None else ("interpreted_text" if normalized_goal.get("problem_contract") else "structured_query_spec"),
            "query_spec": spec,
            "policy": _plain(self.policy),
        }
        run = self.store.create_run(payload, idempotency_key=idempotency_key)
        return run

    def get(self, run_id):
        return self.store.get_run(run_id)

    def revise_goal(self, run_id, expected_revision, amendment):
        """Atomically accept a user amendment and invalidate old execution state."""
        if not isinstance(amendment, dict) or set(amendment) != {"requirements", "query_spec"}:
            raise ValueError("Goal amendment requires requirements and query_spec")
        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")
            run = self.get(run_id)
            if run["revision"] != expected_revision or run.get("active_attempt"):
                raise ConflictError("Stale or active run")
            if run["state"] in TERMINAL_STATES or run["state"] == "cancel_requested":
                raise ConflictError("Run is terminal")
            self._check_payload(amendment)
            old_goal = self._current_goal(run)
            goal = _normalize_goal(run["payload"]["query"], {
                "goal_id": old_goal["goal_id"], "revision": old_goal["revision"] + 1,
                "original_query": old_goal["original_query"],
                "requirements": amendment["requirements"],
                "measurement": old_goal.get("measurement") or {},
            })
            if run["payload"].get("goal_origin") == "interpreted_text":
                from .problem_contracts import ProblemContract, RequirementContract

                layers = self.artifacts.get(run["payload"]["inputs"])
                profile = self.data_context.profile(layers)
                amendment_query = " ".join(item["text"] for item in goal["requirements"])
                requirements = []
                offset = 0
                for item in goal["requirements"]:
                    text = item["text"]
                    parsed = interpret_request(text, profile)
                    if len(parsed.requirements) != 1 or parsed.ambiguities:
                        raise ValueError("Goal amendment has unresolved semantic requirements")
                    requirement = parsed.requirements[0]
                    requirements.append(RequirementContract(
                        item["requirement_id"], (offset, offset + len(text)), requirement.subject,
                        requirement.predicate, requirement.unit, requirement.method,
                        item.get("mandatory", True), requirement.unresolved_slots))
                    offset += len(text) + 1
                goal["problem_contract"] = _plain(ProblemContract(
                    1, goal["goal_id"], goal["revision"], amendment_query, tuple(requirements)))
            spec, plan = self._compile(amendment["query_spec"])
            validate_goal_plan(goal, spec)
            if goal.get("problem_contract"):
                from .acceptance import bind_acceptance

                bind_acceptance(_problem_from_goal(goal), spec, {})
            data = query_spec_to_dict(spec)
            plan_revision = run.get("plan_revision", 0) + 1
            records = [
                ("goals", str(goal["revision"]), goal),
                ("plans", str(plan_revision), {"plan_revision": plan_revision,
                    "query_spec": data, "hash": fingerprint(data)}),
                ("acceptance", str(goal["revision"]), {"goal_revision": goal["revision"],
                    "plan_revision": plan_revision, "requirements": [
                        {"requirement_id": item["requirement_id"],
                         "constraints": item.get("constraints") or {}, "status": "unmet"}
                        for item in goal["requirements"]]}),
                ("invalidations", str(goal["revision"]), {"goal_revision": goal["revision"],
                    "prior_plan_revision": run.get("plan_revision", 0),
                    "invalidated_outputs": sorted(run.get("accepted", {}))}),
            ]
            return self.store.commit_step(
                run_id, expected_revision, "running", epoch=run["epoch"], records=records,
                goal=goal, query_spec=data, plan_revision=plan_revision,
                accepted={}, active_attempt=None, retry_counts={}, question=None,
                runtime_versions=self._runtime_versions(plan),
                coverage={item["requirement_id"]: "unmet" for item in goal["requirements"]},
            )

    def _transition(self, run, state, **updates):
        return self.store.transition(
            run["run_id"], run["revision"], state, epoch=run["epoch"], **updates
        )

    def _compile(self, query_spec):
        spec = _spec(query_spec)
        if len({op.output for op in spec.operations}) != len(spec.operations) or any(
            not op.output for op in spec.operations
        ):
            raise ValueError("Operations require unique explicit output names")
        for op in spec.operations:
            if op.op not in ALLOWED_OPS:
                raise ValueError("Unsupported adaptive operation")
        plan = DeterministicPlanner(PlannerConfig(strict_params=True)).build(spec)
        _topological_order(plan)
        for node in plan.nodes:
            if (
                self.policy.allowed_capabilities
                and node.capability_name not in self.policy.allowed_capabilities
            ):
                raise ValueError("Capability is not allowed by trusted policy")
            self.port.resolver(node.capability_name)
        return spec, plan

    def _plan(self, run):
        payload = run["payload"]
        if payload["goal"].get("interpretation_ambiguities"):
            return self._transition(run, "waiting_for_input", reason="request_ambiguous",
                                    question={"question_id": "plan", "kind": "clarification",
                                              "text": "؛ ".join(payload["goal"]["interpretation_ambiguities"])})
        candidate = payload.get("query_spec")
        if candidate is None and self.planning_provider is not None:
            try:
                layers = self.artifacts.get(payload["inputs"])
                context = {
                    "available_inputs": sorted(layers),
                    "input_layers": self.data_context.profile(layers)["layers"],
                    "input_extent": self.data_context.profile(layers)["extent"],
                    "allowed_capabilities": sorted(ALLOWED_OPS),
                }
                goal = self._goal_contract(payload["goal"])
                run = self._reserve_model(run, {"goal": payload["goal"], "context": context})
                candidate = self.planning_provider.propose(goal, context, None)
                if candidate is not None:
                    # Preserve compatibility for explicit legacy goals. Text-derived
                    # contracts take the strict independent binding path.
                    if payload["goal"].get("problem_contract"):
                        from .acceptance import bind_acceptance

                        bind_acceptance(_problem_from_goal(payload["goal"]), candidate, {})
            except Exception:
                return self._transition(run, "blocked", reason="planning_provider_unavailable")
        if candidate is None:
            parsed = _problem_from_goal(payload["goal"])
            if not parsed.ambiguities and all(not item.unresolved_slots for item in parsed.requirements):
                candidate = _simple_filter_spec(parsed, payload["query"])
                if candidate is not None:
                    candidate = query_spec_to_dict(_spec(candidate))
                    spec, plan = self._compile(candidate)
                    data = query_spec_to_dict(spec)
                    return self.store.commit_step(
                        run["run_id"], run["revision"], "running", epoch=run["epoch"],
                        records=[("plans", "1", {"plan_revision": 1, "query_spec": data, "hash": fingerprint(data)})],
                        query_spec=data, plan_revision=1, accepted={}, invocations=0,
                        patch_count=0, retry_counts={}, active_attempt=None,
                        plan_hashes=[fingerprint(data)], runtime_versions=self._runtime_versions(plan),
                        created_at=time.time(),
                        coverage={r["requirement_id"]: "unmet" for r in payload["goal"]["requirements"]},
                    )
            return self._transition(
                run,
                "waiting_for_input",
                reason="structured_plan_required",
                question={
                    "question_id": "plan",
                    "kind": "query_spec",
                "text": ("؛ ".join(payload["goal"].get("interpretation_ambiguities", [])) or
                         resolve_intent(payload["query"], self.artifacts.get(payload["inputs"]))[1]),
                },
            )
        try:
            spec, plan = self._compile(candidate)
            if payload.get("goal_origin") == "interpreted_text":
                from .acceptance import bind_acceptance

                bind_acceptance(_problem_from_goal(payload["goal"]), spec, {})
            validate_goal_plan(payload["goal"], spec)
            self.artifacts.get(payload["inputs"])
        except (ValueError, LookupError, OSError):
            return self._transition(run, "blocked", reason="invalid_plan_or_snapshot")
        current = self.get(run["run_id"])
        if current["state"] == "cancel_requested":
            return self._transition(current, "cancelled", reason="cancelled_after_planning")
        if (
            time.time() - run.get("submitted_at", run.get("created_at", time.time()))
            > self.policy.deadline_seconds
        ):
            return self._transition(current, "blocked", reason="deadline_exceeded")
        data = query_spec_to_dict(spec)
        return self.store.commit_step(
            run["run_id"],
            run["revision"],
            "running",
            epoch=run["epoch"],
            records=[
                ("plans", "1", {"plan_revision": 1, "query_spec": data, "hash": fingerprint(data)})
            ],
            query_spec=data,
            plan_revision=1,
            accepted={},
            invocations=0,
            patch_count=0,
            retry_counts={},
            active_attempt=None,
            plan_hashes=[fingerprint(data)],
            runtime_versions=self._runtime_versions(plan),
            created_at=time.time(),
            coverage={r["requirement_id"]: "unmet" for r in payload["goal"]["requirements"]},
        )

    def process_next(self, run_id):
        with self._runner_lock() as acquired:
            run = self.get(run_id)
            if not acquired or run["state"] in TERMINAL_STATES:
                return run
            if run["state"] == "waiting_for_input":
                if (
                    time.time() - run.get("submitted_at", time.time())
                    > self.policy.deadline_seconds
                ):
                    return self._transition(run, "blocked", reason="deadline_exceeded")
                if fingerprint(run["payload"]["policy"]) != fingerprint(_plain(self.policy)):
                    return self._transition(run, "blocked", reason="policy_changed")
                if (
                    run.get("question", {}).get("kind") == "repair_plan"
                    and self.decision_provider
                    and self.planning_provider
                ):
                    return self._auto_repair(run)
                return run
            self.store.claim(run_id, self._owner)
            run = self.get(run_id)
            if fingerprint(run["payload"]["policy"]) != fingerprint(_plain(self.policy)):
                return self._transition(run, "blocked", reason="policy_changed")
            if (
                time.time() - run.get("submitted_at", run.get("created_at", time.time()))
                > self.policy.deadline_seconds
            ):
                return self._transition(run, "blocked", reason="deadline_exceeded")
            if run["state"] == "cancel_requested":
                if run.get("active_attempt"):
                    return self._transition(run, "blocked", reason="reconciliation_required")
                return self._transition(run, "cancelled", reason="cancelled_before_next_step")
            if run["state"] == "queued":
                if "submitted_at" not in run:
                    run = self._transition(run, "queued", submitted_at=time.time())
                return self._plan(run)
            if run.get("active_attempt"):
                # Acquiring the scheduler lock cannot certify all effects of a
                # previously interrupted handler. Do not silently repeat it.
                return self._transition(run, "blocked", reason="reconciliation_required")
            if run["state"] != "running":
                return run
            return self._step(run)

    def _step(self, run):
        try:
            _, plan = self._compile(run["query_spec"])
            if self._runtime_versions(plan) != run.get("runtime_versions"):
                return self._transition(run, "blocked", reason="runtime_version_changed")
            inputs = self.artifacts.get(run["payload"]["inputs"])
            accepted = run.get("accepted", {})
            state = {key: self.artifacts.get(value["artifact"]) for key, value in accepted.items()}
            node = next(
                (node for node in _topological_order(plan) if node.id not in accepted), None
            )
        except (ValueError, LookupError, OSError):
            return self._transition(run, "blocked", reason="snapshot_or_capability_changed")
        if time.time() < run.get("retry_not_before", 0):
            return run
        if node is None:
            outputs = {
                node.metadata.get("logical_output") or node.id: state[node.id]
                for node in plan.nodes
                if node.id in state
            }
            current_goal = self._current_goal(run)
            spec = _spec(run["query_spec"])
            try:
                validate_goal_plan(current_goal, spec)
            except ValueError:
                return self._transition(run, "blocked", reason="goal_plan_binding_invalid",
                                        coverage={item["requirement_id"]: "unmet"
                                                  for item in current_goal["requirements"]})
            if run["payload"].get("goal_origin") == "interpreted_text" and current_goal.get("problem_contract"):
                problem = _problem_from_goal(current_goal)
                from .acceptance import assess_coverage, bind_acceptance
                from .problem_contracts import EvidenceRef, OutcomeAssessment

                try:
                    contract = bind_acceptance(problem, spec, {})
                except ValueError:
                    return self._transition(run, "blocked", reason="acceptance_binding_invalid",
                                            coverage={item["requirement_id"]: "unmet"
                                                      for item in current_goal["requirements"]})
                stored = {item.get("attempt_id"): item for item in self.store.records(run["run_id"], "attempts")}
                assessments = []
                for requirement_id, binding in contract.bindings.items():
                    op = next((item for item in spec.operations if item.output == binding.output_ref), None)
                    if op is None:
                        assessments.append(OutcomeAssessment(requirement_id, "unmet"))
                        continue
                    node = next(item for item in plan.nodes if item.metadata.get("logical_output") == op.output)
                    accepted_item = run.get("accepted", {}).get(node.id)
                    attempt = stored.get(accepted_item.get("assessment_ref")) if accepted_item else None
                    passed = bool(attempt and attempt.get("acceptance_outcome") == "passed")
                    evidence = ()
                    if passed and binding.output_ref in outputs:
                        evidence = (EvidenceRef(binding.output_ref, str(run.get("plan_revision", 1)), fingerprint(outputs[binding.output_ref])),)
                    assessments.append(OutcomeAssessment(requirement_id, "satisfied" if passed else "unmet", evidence))
                coverage = {key: value.outcome for key, value in assess_coverage(contract, assessments).items()}
            else:
                coverage = goal_coverage(current_goal, spec, outputs)
                from .acceptance import AcceptanceBinding, AcceptanceContract, assess_coverage
                from .problem_contracts import EvidenceRef, OutcomeAssessment

                bindings = {}
                outcomes = []
                stored = {item.get("attempt_id"): item for item in self.store.records(run["run_id"], "attempts")}
                for requirement in current_goal["requirements"]:
                    requirement_id = requirement["requirement_id"]
                    constraints = requirement.get("constraints") or {}
                    output_ref = constraints.get("output_source")
                    op = next((item for item in spec.operations if item.output == output_ref), None)
                    if op is None:
                        continue
                    bindings[requirement_id] = AcceptanceBinding(
                        requirement_id, requirement["text"], next(iter(op.inputs.values()), ""), op.op, op.output
                    )
                    node = next(item for item in plan.nodes if item.metadata.get("logical_output") == op.output)
                    accepted_item = run.get("accepted", {}).get(node.id)
                    attempt = stored.get(accepted_item.get("assessment_ref")) if accepted_item else None
                    passed = bool(attempt and attempt.get("acceptance_outcome") == "passed")
                    evidence = (EvidenceRef(op.output, str(run.get("plan_revision", 1)), fingerprint(outputs[op.output])),) if passed and op.output in outputs else ()
                    outcomes.append(OutcomeAssessment(requirement_id, "satisfied" if passed else "unmet", evidence))
                if bindings:
                    contract = AcceptanceContract(current_goal["goal_id"], current_goal["revision"], bindings)
                    coverage = {key: value.outcome for key, value in assess_coverage(contract, outcomes).items()}
                elif all((item.get("constraints") or {}).get("output_source") is None for item in current_goal["requirements"]):
                    # Preserve the documented legacy output contract when no
                    # semantic constraints were supplied by its caller.
                    coverage = goal_coverage(current_goal, spec, outputs)
            mandatory = [
                r for r in self._current_goal(run)["requirements"] if r.get("mandatory", True)
            ]
            coverage = {item["requirement_id"]: coverage.get(item["requirement_id"], "unmet")
                        for item in current_goal["requirements"]}
            complete = bool(mandatory) and all(
                coverage[r["requirement_id"]] == "satisfied" for r in mandatory
            )
            return self._transition(
                run,
                "succeeded"
                if complete
                else (
                    "partially_succeeded"
                    if self.policy.allow_partial
                    and any(v == "satisfied" for v in coverage.values())
                    else "blocked"
                ),
                coverage=coverage,
                reason=None if complete else "unmet_requirements",
            )
        if run.get("invocations", 0) >= self.policy.max_invocations:
            return self._transition(run, "blocked", reason="invocation_budget_exhausted")
        try:
            kwargs = self.port.arguments(node, initial_inputs=inputs, state=state)
        except (ValueError, LookupError, RuntimeError):
            return self._transition(run, "blocked", reason="input_resolution_failed")
        assessment = evaluate_inputs(node, kwargs, self._current_goal(run))
        if assessment["status"] != "passed":
            return self._reject(run, node, assessment, "preconditions")
        attempt_id = str(uuid.uuid4())
        run = self._transition(
            run, "running", active_attempt=attempt_id, invocations=run.get("invocations", 0) + 1
        )
        started = time.monotonic()
        try:
            outcome = self.port.execute(node, initial_inputs=inputs, state=state)
            if outcome.success:
                assessment = evaluate_output(node, kwargs, outcome.output, self._current_goal(run))
            else:
                assessment = {
                    "status": "rejected",
                    "reason_codes": ["capability_execution_failed"],
                    "metrics": {},
                }
            manifest = self.artifacts.put(outcome.output) if outcome.success else None
        except (ValueError, LookupError, OSError):
            outcome = None
            assessment = {
                "status": "rejected",
                "reason_codes": ["invalid_output_or_storage"],
                "metrics": {},
            }
            manifest = None
        current = self.get(run["run_id"])
        observation = {
            "observation_id": attempt_id,
            "step_id": node.id,
            "plan_revision": run["plan_revision"],
            "assessment": assessment,
            "duration_seconds": time.monotonic() - started,
        }
        record = {
            "attempt_id": attempt_id,
            "step_id": node.id,
            "plan_revision": run["plan_revision"],
            "artifact": manifest,
            "execution_outcome": "succeeded" if outcome and outcome.success else "failed",
            "acceptance_outcome": assessment["status"],
        }
        records = [
            ("attempts", attempt_id, record),
            ("observations", attempt_id, observation),
            ("assessments", attempt_id, assessment),
        ]
        if current["epoch"] != run["epoch"]:
            raise ConflictError("Run fencing epoch changed during invocation")
        if current["state"] == "cancel_requested":
            return self.store.commit_step(
                current["run_id"],
                current["revision"],
                "cancelled",
                records=records,
                epoch=run["epoch"],
                active_attempt=None,
                reason="cancelled_after_step",
            )
        if current["revision"] != run["revision"]:
            raise ConflictError("Run changed during invocation")
        if assessment["status"] != "passed":
            error = outcome.structured_error if outcome else None
            retries = dict(run.get("retry_counts", {}))
            count = retries.get(node.id, 0)
            if (
                isinstance(error, dict)
                and error.get("retryable") is True
                and error.get("code")
                in {"timeout", "temporarily_unavailable", "rate_limited", "connection_reset"}
                and count < self.policy.max_retries
            ):
                retries[node.id] = count + 1
                record["structured_error"] = {"code": error["code"], "retryable": True}
                return self.store.commit_step(
                    run["run_id"],
                    run["revision"],
                    "running",
                    epoch=run["epoch"],
                    records=records,
                    active_attempt=None,
                    retry_counts=retries,
                    retry_not_before=time.time() + min(30, 2**count),
                )
            return self.store.commit_step(
                run["run_id"],
                run["revision"],
                "waiting_for_input",
                epoch=run["epoch"],
                records=records,
                active_attempt=None,
                reason=assessment["reason_codes"][0],
                question={"question_id": attempt_id, "kind": "repair_plan"},
                rejected_step=node.id,
            )
        accepted[node.id] = {
            "artifact": manifest,
            "node_hash": fingerprint(node),
            "assessment_ref": attempt_id,
        }
        return self.store.commit_step(
            run["run_id"],
            run["revision"],
            "running",
            epoch=run["epoch"],
            records=records,
            accepted=accepted,
            active_attempt=None,
        )

    def _reject(self, run, node, assessment, stage):
        observation_id = str(uuid.uuid4())
        records = [
            ("assessments", observation_id, assessment),
            (
                "observations",
                observation_id,
                {
                    "observation_id": observation_id,
                    "step_id": node.id,
                    "stage": stage,
                    "assessment": assessment,
                },
            ),
        ]
        probe_count = run.get("probe_count", 0)
        if probe_count < self.policy.max_probes:
            # Read-only diagnostics use immutable snapshots; they never invoke a
            # capability or count an inconclusive assessment as acceptance.
            layers = self.artifacts.get(run["payload"]["inputs"])
            metrics = {
                name: {
                    "feature_count": len(features(value) or []),
                    "declared_crs": value.get("metadata", {}).get("crs"),
                }
                for name, value in layers.items()
            }
            records.append(
                (
                    "observations",
                    observation_id + ":probe",
                    {
                        "observation_id": observation_id + ":probe",
                        "kind": "input_diagnostic",
                        "evidence_refs": [observation_id],
                        "metrics": metrics,
                        "plan_revision": run["plan_revision"],
                        "step_id": node.id,
                    },
                )
            )
            probe_count += 1
        return self.store.commit_step(
            run["run_id"],
            run["revision"],
            "waiting_for_input",
            epoch=run["epoch"],
            records=records,
            probe_count=probe_count,
            reason=assessment["reason_codes"][0],
            rejected_step=node.id,
            question={"question_id": observation_id, "kind": "repair_plan"},
        )

    def cancel(self, run_id):
        for _ in range(5):
            run = self.get(run_id)
            if run["state"] in TERMINAL_STATES or run["state"] == "cancel_requested":
                return run
            try:
                return self._transition(run, "cancel_requested")
            except ConflictError:
                continue
        raise ConflictError("Run is changing; retry cancellation")

    def apply_patch(self, run_id, query_spec, expected_revision):
        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")
            return self._apply_patch(run_id, query_spec, expected_revision)

    def _apply_patch(self, run_id, query_spec, expected_revision):
        run = self.get(run_id)
        if run["revision"] != expected_revision:
            raise ConflictError("Stale run revision")
        if (
            run["state"] in TERMINAL_STATES
            or run["state"] == "cancel_requested"
            or run.get("active_attempt")
        ):
            raise ConflictError("Run is not patchable")
        if run.get("patch_count", 0) >= self.policy.max_patches:
            return self._transition(run, "blocked", reason="patch_budget_exhausted")
        spec, plan = self._compile(query_spec)
        validate_goal_plan(self._current_goal(run), spec)
        old_spec = _spec(run["query_spec"])
        from .lineage import validate_preserved_bindings

        validate_preserved_bindings(self._compile(old_spec)[1], plan)
        if spec.goal != old_spec.goal or spec.raw_query != old_spec.raw_query:
            raise ValueError("Patch must preserve goal semantics")
        old_ops = {op.output: op for op in old_spec.operations}
        new_ops = {op.output: op for op in spec.operations}
        for ref, op in old_ops.items():
            old_semantics = {k: v for k, v in op.params.items() if k in _SEMANTIC_PARAMS}
            new = new_ops.get(ref)
            if old_semantics and (
                new is None
                or old_semantics != {k: v for k, v in new.params.items() if k in _SEMANTIC_PARAMS}
            ):
                raise ValueError("Patch cannot alter goal semantic constraints")

        def semantics(operations):
            return [
                (op.op, {k: v for k, v in op.params.items() if k in _SEMANTIC_PARAMS})
                for op in operations
                if any(k in op.params for k in _SEMANTIC_PARAMS)
            ]

        if semantics(old_spec.operations) != semantics(spec.operations):
            raise ValueError("Patch cannot add or remove goal semantic constraints")
        data = query_spec_to_dict(spec)
        digest = fingerprint(data)
        if digest in run.get("plan_hashes", []):
            return self._transition(run, "blocked", reason="no_progress")
        old_nodes = {n.id: n for n in self._compile(run["query_spec"])[1].nodes}
        new_nodes = {n.id: n for n in plan.nodes}
        accepted = dict(run.get("accepted", {}))
        invalid = {
            node_id
            for node_id in old_nodes
            if node_id not in new_nodes
            or fingerprint(old_nodes[node_id]) != fingerprint(new_nodes[node_id])
        }
        for node in _topological_order(plan):
            if any(dep in invalid for dep in node.needs):
                invalid.add(node.id)
        accepted = {key: value for key, value in accepted.items() if key not in invalid}
        revision = run.get("plan_revision", 0) + 1
        return self.store.commit_step(
            run_id,
            run["revision"],
            "running",
            epoch=run["epoch"],
            records=[
                (
                    "plans",
                    str(revision),
                    {
                        "plan_revision": revision,
                        "query_spec": data,
                        "hash": digest,
                        "parent": run.get("plan_revision"),
                    },
                )
            ],
            query_spec=data,
            plan_revision=revision,
            accepted=accepted,
            runtime_versions=self._runtime_versions(plan),
            patch_count=run.get("patch_count", 0) + 1,
            plan_hashes=[*run.get("plan_hashes", []), digest],
            question=None,
            reason=None,
        )

    def clarify(self, run_id, question_id, expected_revision, answer):
        run = self.get(run_id)
        if run["revision"] != expected_revision or run["state"] != "waiting_for_input":
            raise ConflictError("Stale clarification")
        if (run.get("question") or {}).get("question_id") != question_id:
            raise ConflictError("Unknown clarification question")
        self._check_payload(answer)
        if isinstance(answer, dict) and isinstance(answer.get("text"), str):
            candidate, question = resolve_intent(
                answer["text"], self.artifacts.get(run["payload"]["inputs"])
            )
            if candidate is None:
                return self._transition(
                    run,
                    "waiting_for_input",
                    question={"question_id": question_id, "kind": "query_spec", "text": question},
                )
            candidate["raw_query"] = run["payload"]["query"]
            goal = dict(self._current_goal(run))
            op = candidate["operations"][0]
            constraints = {
                "output_source": op["output"],
                "output_kind": "vector",
                "operation": op["op"],
            }
            if "where" in op["params"]:
                constraints["where"] = op["params"]["where"]
            goal["requirements"] = [
                {
                    "requirement_id": "analysis",
                    "text": answer["text"],
                    "mandatory": True,
                    "constraints": constraints,
                }
            ]
            answer = {"goal": goal, "query_spec": candidate}
        if not isinstance(answer, dict) or not isinstance(answer.get("query_spec"), dict):
            raise ValueError("Clarification requires a structured query_spec")
        if "goal" in answer:
            goal = _normalize_goal(run["payload"]["query"], answer["goal"])
            if goal["goal_id"] != self._current_goal(run)["goal_id"]:
                raise ValueError("Goal identity must be preserved")
            goal["revision"] = self._current_goal(run)["revision"] + 1
            spec, _ = self._compile(answer["query_spec"])
            validate_goal_plan(goal, spec)
            run = self.store.commit_step(
                run_id,
                run["revision"],
                run["state"],
                epoch=run["epoch"],
                records=[("goals", str(goal["revision"]), goal)],
                goal=goal,
            )
            expected_revision = run["revision"]
        if run.get("query_spec") is not None:
            return self.apply_patch(run_id, answer["query_spec"], expected_revision)
        payload = dict(run["payload"])
        # Original payload remains immutable. Plan supplied through clarification
        # becomes a separate revision, not an edit to the stored request.
        spec, plan = self._compile(answer["query_spec"])
        validate_goal_plan(self._current_goal(run), spec)
        data = query_spec_to_dict(spec)
        return self.store.commit_step(
            run_id,
            run["revision"],
            "running",
            epoch=run["epoch"],
            records=[
                ("clarifications", question_id, {"query_spec": data}),
                ("plans", "1", {"plan_revision": 1, "query_spec": data, "hash": fingerprint(data)}),
            ],
            query_spec=data,
            plan_revision=1,
            accepted={},
            invocations=0,
            patch_count=0,
            retry_counts={},
            active_attempt=None,
            plan_hashes=[fingerprint(data)],
            question=None,
            runtime_versions=self._runtime_versions(plan),
            created_at=time.time(),
            coverage={r["requirement_id"]: "unmet" for r in payload["goal"]["requirements"]},
        )

    @staticmethod
    def _check_payload(value):
        def depth(item, level=0):
            if level > 16:
                raise ValueError("Payload nesting limit exceeded")
            if isinstance(item, dict):
                for child in item.values():
                    depth(child, level + 1)
            elif isinstance(item, list):
                for child in item:
                    depth(child, level + 1)

        depth(value)
        if len(canonical(value)) > 2 * 1024 * 1024:
            raise ValueError("Payload budget exceeded")

    def _reserve_model(self, run, value):
        if run.get("model_calls", 0) >= self.policy.max_model_calls:
            raise ValueError("model_call_budget_exhausted")
        if len(canonical(value)) > self.policy.max_provider_input_bytes:
            raise ValueError("provider_input_budget_exhausted")
        if self.policy.max_provider_cost is not None:
            # No pricing estimator is currently certified. Never pretend that
            # an unknown monetary reservation satisfies a monetary cap.
            raise ValueError("provider_cost_unverifiable")
        return self._transition(run, run["state"], model_calls=run.get("model_calls", 0) + 1)

    def _auto_repair(self, run):
        from .contracts import PlanPatch
        from .providers import DecisionRequest

        question = run.get("question") or {}
        observation_id = question.get("question_id")
        if run.get("judged_observation") == observation_id:
            return run
        if run.get("patch_count", 0) >= self.policy.max_patches:
            return self._transition(run, "blocked", reason="patch_budget_exhausted")
        evidence = {
            "observation_id": observation_id,
            "reason_codes": [run.get("reason")],
            "step_id": run.get("rejected_step"),
        }
        context = {
            "input_layers": self.data_context.profile(self.artifacts.get(run["payload"]["inputs"]))[
                "layers"
            ],
            "input_extent": self.data_context.profile(self.artifacts.get(run["payload"]["inputs"]))[
                "extent"
            ],
            "current_plan": run["query_spec"],
            "plan_revision": run["plan_revision"],
            "goal_revision": self._current_goal(run)["revision"],
            "available_inputs": sorted(self.artifacts.get(run["payload"]["inputs"])),
            "allowed_capabilities": sorted(ALLOWED_OPS),
        }
        try:
            run = self._reserve_model(run, {"context": context, "evidence": evidence})
            request = DecisionRequest(
                str(uuid.uuid4()),
                observation_id,
                {**context, **evidence},
                {
                    "PATCH_PLAN": "Request a bounded plan repair preserving all goal constraints",
                    "ASK_USER": "Obtain missing data or clarify the goal",
                    "ABSTAIN": "Evidence is insufficient to choose a repair",
                },
            )
            decision = self.decision_provider.evaluate(request)
            current = self.get(run["run_id"])
            if current["state"] == "cancel_requested":
                return self._transition(current, "cancelled", reason="cancelled_after_decision")
            if time.time() - run.get("submitted_at", time.time()) > self.policy.deadline_seconds:
                return self._transition(current, "blocked", reason="deadline_exceeded")
            run = self.store.commit_step(
                run["run_id"],
                run["revision"],
                run["state"],
                epoch=run["epoch"],
                records=[("decisions", request.request_id, _plain(decision))],
                judged_observation=observation_id,
            )
            if not decision.can_act(observation_id=observation_id, hard_checks_passed=True):
                return run
            if decision.selected != "PATCH_PLAN":
                return run
            run = self._reserve_model(
                run, {"context": context, "evidence": evidence, "goal": self._current_goal(run)}
            )
            proposal = self.planning_provider.propose(
                self._goal_contract(self._current_goal(run)), context, evidence
            )
            if (
                not isinstance(proposal, PlanPatch)
                or proposal.base_revision != run["plan_revision"]
            ):
                raise ValueError("invalid_patch_revision")
            if list(proposal.evidence_refs) != [observation_id]:
                raise ValueError("invalid_patch_evidence")
            candidate = json.loads(canonical(run["query_spec"]))
            operations = candidate["operations"]
            for edit in proposal.edits:
                kind, ref = edit["op"], edit["step_id"]
                existing = next((op for op in operations if op["output"] == ref), None)
                value = _plain(edit.get("value"))
                if kind in {"add_step", "replace_step"}:
                    if not isinstance(value, dict) or value.get("output") != ref:
                        raise ValueError("invalid_step_edit")
                    if kind == "add_step":
                        if existing is not None:
                            raise ValueError("duplicate_step_edit")
                        operations.append(value)
                    elif existing is not None:
                        operations[operations.index(existing)] = value
                    else:
                        raise ValueError("missing_step_edit")
                elif existing is None:
                    raise ValueError("missing_step_edit")
                elif kind == "remove_step":
                    operations.remove(existing)
                elif kind == "replace_parameter":
                    if set(value) != {"name", "value"} or not isinstance(value["name"], str):
                        raise ValueError("invalid_parameter_edit")
                    existing["params"][value["name"]] = value["value"]
                elif kind == "rebind_input":
                    if set(value) != {"role", "ref"} or not isinstance(value["ref"], str):
                        raise ValueError("invalid_input_edit")
                    existing["inputs"][value["role"]] = value["ref"]
                else:
                    raise ValueError("invalid_patch_edit")
            return self._apply_patch(run["run_id"], candidate, run["revision"])
        except ConflictError:
            raise
        except Exception:
            current = self.get(run["run_id"])
            if current["state"] == "cancel_requested":
                return current
            return self._transition(current, "blocked", reason="repair_unavailable_or_invalid")

    @staticmethod
    def _current_goal(run):
        return run.get("goal") or run["payload"]["goal"]

    @staticmethod
    def _goal_contract(goal):
        return GoalSpec(
            goal["goal_id"],
            goal["revision"],
            goal["original_query"],
            tuple(
                Requirement(
                    r["requirement_id"],
                    r["text"],
                    r.get("mandatory", True),
                    r.get("constraints") or {},
                )
                for r in goal["requirements"]
            ),
            goal.get("measurement") or {},
        )

    @staticmethod
    def _configuration_files():
        from orchestrator.plugin_config_store import find_config_dir

        root = find_config_dir()
        return sorted(path for path in root.glob("*") if path.suffix in {".yaml", ".yml", ".json"})

    def _runtime_versions(self, plan):
        versions = {
            "configuration": fingerprint(
                {
                    str(path): {
                        "content": fingerprint(path.read_text()),
                        "environment": {
                            name: os.environ.get(name)
                            for name in re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)", path.read_text())
                        },
                    }
                    for path in self._configuration_files()
                }
            )
        }
        for node in plan.nodes:
            function = self.port.resolver(node.capability_name)
            path = inspect.getsourcefile(function)
            code_hash = fingerprint(Path(path).read_text()) if path else fingerprint(repr(function))
            versions[node.id] = fingerprint(
                {"node": node, "source": code_hash}
            )
        return versions

    def result(self, run_id):
        run = self.get(run_id)
        if run["state"] not in TERMINAL_STATES:
            raise ConflictError("Result is not terminal")
        from .outputs import compose_result

        accepted = run.get("accepted", {})
        outputs = {key: self.artifacts.get(value["artifact"]) for key, value in accepted.items()}
        manifests = {key: value["artifact"] for key, value in accepted.items()}
        return compose_result(run, outputs, manifests, self.store.records(run_id, "observations"))
