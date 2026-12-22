"""Bounded, durable product control around the existing spatial DAG runtime.

No network/SQL/code generation is executed here. Bounded dataset references
are executed only by operations with an explicit streaming-safe contract.
"""

from __future__ import annotations

import dataclasses
import fcntl
import functools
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
from .execution import (
    PrivateArtifactStore,
    StepExecutionPort,
    StepOutcome,
    canonical,
    fingerprint,
    json_value,
)
from .goals import resolve_intent
from .intent import interpret_request
from .store import ConflictError
from .workers import ResourceLimits, WorkerSupervisor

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
        telemetry=None,
        budget_ledger=None,
        artifact_store=None,
        scheduler=None,
    ):
        if not context_id or store.context_id != context_id:
            raise ValueError("Trusted context must match store")
        self.store = store
        self.context_id = context_id
        self._store_path = Path(getattr(store, "path", Path(artifact_root) / "adaptive-state"))
        self.policy = policy or RunPolicy()
        self.port = StepExecutionPort(registry)
        self.worker_supervisor = WorkerSupervisor(max_workers=1)
        self.artifacts = artifact_store or PrivateArtifactStore(
            artifact_root, context_id=store.context_id,
            max_storage_bytes=self.policy.max_artifact_storage_bytes,
        )
        if getattr(self.artifacts, "context_id", None) != store.context_id:
            raise ValueError("artifact store scope must match run store")
        from .context import DataContextService

        self.data_context = data_context or DataContextService()
        dataset_registry = getattr(self.data_context, "dataset_registry", None)
        if dataset_registry is not None and dataset_registry.scope != context_id:
            raise ValueError("dataset registry scope must match run context")
        self.decision_provider = decision_provider
        self.planning_provider = planning_provider
        if telemetry is None:
            from .telemetry import SafeTelemetry

            telemetry = SafeTelemetry()
        self.telemetry = telemetry
        self.telemetry_failures = 0
        if budget_ledger is None:
            from .budgets import BudgetLedger

            budget_ledger = BudgetLedger(str(self._store_path) + ".budgets.sqlite")
        self.budget_ledger = budget_ledger
        self.scheduler = scheduler
        from .conversation_store import ScopedConversationStore

        self.conversation_memory = ScopedConversationStore(
            str(self._store_path) + ".conversation-memory.sqlite"
        )
        self._owner = "adaptive:" + context_id
        self._lock_path = Path(str(self._store_path) + ".adaptive-runner.lock")

    def save_preferences(self, conversation_id, preferences, *, opt_out=False):
        self.conversation_memory.save(
            self.context_id, conversation_id, preferences, opt_out=opt_out
        )

    def get_preferences(self, conversation_id):
        return self.conversation_memory.load_context(self.context_id, conversation_id)

    def delete_preferences(self, conversation_id):
        return self.conversation_memory.delete(self.context_id, conversation_id)

    def collect_garbage(self, *, older_than_seconds=30 * 86400, now=None):
        """Reconcile live refs and GC under the run lock shared with writers."""
        from contextlib import nullcontext

        from .retention import collect_garbage

        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")

            def live_references():
                refs = set()
                clock = time.time() if now is None else now
                retention_cutoff = clock - older_than_seconds
                for run in self.store.list_runs():
                    terminal = run.get("state") in TERMINAL_STATES
                    expired = (terminal and not run.get("pinned")
                               and run.get("submitted_at", clock) < retention_cutoff)
                    if expired:
                        continue
                    initial = run.get("payload", {}).get("inputs")
                    if isinstance(initial, dict) and initial.get("sha256"):
                        refs.add(initial["sha256"])
                    for accepted in (run.get("accepted") or {}).values():
                        manifest = accepted.get("artifact")
                        if isinstance(manifest, dict) and manifest.get("sha256"):
                            refs.add(manifest["sha256"])
                    for attempt in self.store.records(run["run_id"], "attempts"):
                        manifest = attempt.get("artifact")
                        if isinstance(manifest, dict) and manifest.get("sha256"):
                            refs.add(manifest["sha256"])
                return refs

            return collect_garbage(
                self.artifacts,
                live_refs=live_references,
                reference_lock=nullcontext(),
                older_than_seconds=older_than_seconds,
                now=now,
            )

    def pin_run(self, run_id, pinned=True):
        if not isinstance(pinned, bool):
            raise ValueError("pinned must be boolean")
        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")
            run = self.get(run_id)
            return self.store.transition(
                run_id, run["revision"], run["state"], epoch=run["epoch"], pinned=pinned
            )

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

    def submit(self, query, inputs, goal=None, query_spec=None, idempotency_key=None,
               conversation_id=None, principal_id=None):
        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")
            return self._submit_under_runner_lock(
                query, inputs, goal, query_spec, idempotency_key, conversation_id, principal_id
            )

    def _submit_under_runner_lock(self, query, inputs, goal, query_spec, idempotency_key,
                                  conversation_id, principal_id):
        supplied_spec = query_spec is not None
        if not isinstance(query, str) or not query.strip() or not isinstance(inputs, dict):
            raise ValueError("A query and named vector inputs are required")
        resource_refs = self._input_resource_refs(inputs)
        authorizer = getattr(self, "action_authorizer", None)
        if authorizer is not None and any(
            not authorizer.authorize(principal_id, self.context_id, "execute", ref).allowed
            for ref in resource_refs
        ):
            raise PermissionError("source resource access denied")
        if self.data_context is not None:
            inputs = self.data_context.prepare(inputs)
        for name, value in inputs.items():
            if (
                not isinstance(name, str)
                or not name
                or name.startswith("$")
                or (features(value) is None and not (
                    isinstance(value, dict) and set(value) == {"dataset_ref"}))
            ):
                raise ValueError("Only named, materialized vector inputs are supported")
        self._check_payload(
            {
                "query": query,
                "inputs": inputs,
                "goal": _plain(goal),
                "query_spec": _plain(query_spec),
                "conversation_id": conversation_id,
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
            "conversation_id": conversation_id,
            "principal_id": principal_id,
            "authorized_resources": resource_refs,
        }
        existing = getattr(self.store, "find_idempotent", lambda *_: None)(payload, idempotency_key)
        if existing is not None:
            return existing
        candidate_id = str(uuid.uuid4())
        if self.scheduler is not None:
            self.scheduler.enqueue(self.context_id, candidate_id)
        try:
            run = self.store.create_run(
                payload, idempotency_key=idempotency_key, run_id=candidate_id
            )
        except Exception:
            if self.scheduler is not None:
                self.scheduler.discard_unstarted(self.context_id, candidate_id)
            raise
        if self.scheduler is not None and run["run_id"] != candidate_id:
            self.scheduler.discard_unstarted(self.context_id, candidate_id)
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
                self._manifest_record(run["payload"], plan, plan_revision),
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
        changed = self.store.transition(
            run["run_id"], run["revision"], state, epoch=run["epoch"], **updates
        )
        try:
            self.telemetry.record_transition({
                "run_id": run["run_id"],
                "goal_id": run.get("goal", {}).get("goal_id"),
                "stage": state,
                "status": state,
            })
        except Exception:
            # Telemetry outage must not change the durable control decision.
            self.telemetry_failures += 1
        return changed

    def _execute_isolated(self, node, inputs, state, attempt_id, *, run_id=None, runtime_version=None):
        from .execution import StepOutcome
        from .runtime_ports import RuntimeBridge

        limits = ResourceLimits(
            timeout_seconds=min(self.policy.worker_timeout_seconds, self.policy.deadline_seconds),
            memory_bytes=self.policy.worker_memory_bytes,
            cpu_seconds=self.policy.worker_cpu_seconds,
        )
        override = self.port.__dict__.get("execute")
        if override is not None:
            target = functools.partial(override, node, initial_inputs=inputs, state=state)
        else:
            target = functools.partial(
                self.port.execute_resolved, node, inputs, state,
                self.port.resolver(node.capability_name),
            )
        version = runtime_version or fingerprint(node)
        trusted_run_id = run_id or f"{self.context_id}:dataset"

        def execute_request(request):
            if request.run_id != trusted_run_id or request.step_id != node.id:
                raise ValueError("runtime request identity mismatch")
            handle = self.worker_supervisor.start(target, attempt_id=request.attempt_id, limits=limits)
            return self.worker_supervisor.result(handle)

        bridge = RuntimeBridge(execute_request, runtime_version=version)
        request = bridge.request(
            run_id=trusted_run_id, attempt_id=attempt_id, step_id=node.id, runtime_version=version
        )
        try:
            return bridge.execute_once(request)
        except TimeoutError:
            return StepOutcome(False, None, [], "worker timed out",
                               {"retryable": True, "code": "timeout"})
        except RuntimeError as exc:
            return StepOutcome(False, None, [], "worker failed",
                               {"retryable": False, "code": "worker_failed",
                                "issue_class": type(exc).__name__})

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

    def _provider_projection(self, payload):
        from .authorization import project_provider_data

        policy = dict(self.policy.provider_data_policy)
        return project_provider_data(payload, policy)

    @staticmethod
    def _input_resource_refs(inputs):
        refs = []
        for value in inputs.values():
            if isinstance(value, dict):
                for key in ("source_ref", "upload_ref", "dataset_ref"):
                    ref = value.get(key)
                    if isinstance(ref, str) and ref:
                        refs.append(ref)
        return sorted(set(refs))

    def _manifest_record(self, payload, plan, revision):
        from .reproducibility import create_manifest

        versions = self._runtime_versions(plan)
        for label, provider in (("planning_provider", self.planning_provider),
                                ("decision_provider", self.decision_provider)):
            if provider is not None:
                versions[label] = str(getattr(provider, "model", type(provider).__name__))
        manifest = create_manifest(
            versions,
            seed=payload.get("seed"),
            environment={"python": f"{os.sys.version_info.major}.{os.sys.version_info.minor}"},
            data_hashes=[payload["inputs"]["sha256"]],
            config={"policy": payload.get("policy", {})},
        )
        return ("manifests", str(revision), manifest)

    def _plan(self, run):
        payload = run["payload"]
        if payload["goal"].get("interpretation_ambiguities"):
            return self._transition(run, "waiting_for_input", reason="request_ambiguous",
                                    question={"question_id": "plan", "kind": "clarification",
                                              "text": "؛ ".join(payload["goal"]["interpretation_ambiguities"])})
        candidate = payload.get("query_spec")
        if candidate is None and self.planning_provider is not None:
            try:
                if not self._run_authorized(run, "provider"):
                    return self._transition(run, "blocked", reason="provider_authorization_revoked")
                layers = self.artifacts.get(payload["inputs"])
                context = {
                    "available_inputs": sorted(layers),
                    "input_layers": self.data_context.profile(layers)["layers"],
                    "input_extent": self.data_context.profile(layers)["extent"],
                    "allowed_capabilities": sorted(ALLOWED_OPS),
                }
                goal = self._goal_contract(payload["goal"])
                run = self._reserve_model(
                    run, {"goal": payload["goal"], "context": context}, self.planning_provider
                )
                try:
                    candidate = self.planning_provider.propose(
                        goal, self._provider_projection(context), None
                    )
                finally:
                    self._settle_model(run, self.planning_provider)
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
                        records=[("plans", "1", {"plan_revision": 1, "query_spec": data, "hash": fingerprint(data)}),
                                 self._manifest_record(payload, plan, 1)],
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
                ("plans", "1", {"plan_revision": 1, "query_spec": data, "hash": fingerprint(data)}),
                self._manifest_record(payload, plan, 1),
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
            if not self._run_authorized(run, "execute"):
                return self._transition(run, "blocked", reason="authorization_revoked")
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

    def _run_authorized(self, run, action):
        authorizer = getattr(self, "action_authorizer", None)
        if authorizer is None:
            return not getattr(self, "require_action_authorizer", False)
        principal = run.get("payload", {}).get("principal_id")
        if not authorizer.authorize(principal, self.context_id, action).allowed:
            return False
        return all(
            authorizer.authorize(principal, self.context_id, action, resource).allowed
            for resource in run.get("payload", {}).get("authorized_resources", ())
        )

    def _execute_dataset_filter_batches(self, node, inputs, state, dataset_name, ref, registry,
                                        goal, first_batch, deadline_at):
        output_features = []
        batch_assessments = []
        input_count = output_count = output_bytes = batch_count = 0
        metadata = registry.metadata(ref)
        cursor = 0
        while cursor < ref.count:
            if time.time() >= deadline_at:
                return (StepOutcome(False, None, [], "dataset step deadline exceeded"),
                        {"status": "rejected", "reason_codes": ["dataset_step_deadline_exceeded"],
                         "metrics": {"batch_count": batch_count}})
            if batch_count >= 256:
                return (StepOutcome(False, None, [], "dataset step batch budget exceeded"),
                        {"status": "rejected", "reason_codes": ["dataset_step_budget_exceeded"],
                         "metrics": {"batch_count": batch_count}})
            batch = first_batch if cursor == 0 else registry.read_batch(ref, cursor=cursor, limit=256)
            batch_fc = {"type": "FeatureCollection", "features": list(batch.features), "metadata": metadata}
            batch_inputs = dict(inputs)
            batch_inputs[dataset_name] = batch_fc
            kwargs = self.port.arguments(node, initial_inputs=batch_inputs, state=state)
            input_assessment = evaluate_inputs(node, kwargs, goal)
            if input_assessment["status"] != "passed":
                return (StepOutcome(False, None, [], "batch input rejected"), input_assessment)
            outcome = self._execute_isolated(node, batch_inputs, state, str(uuid.uuid4()))
            if not outcome.success:
                return (outcome, {"status": "rejected", "reason_codes": ["capability_execution_failed"],
                                  "metrics": {"batch_count": batch_count}})
            assessment = evaluate_output(node, kwargs, outcome.output, goal)
            batch_assessments.append(assessment)
            if assessment["status"] != "passed":
                return (StepOutcome(False, None, outcome.trace, "batch output rejected"), assessment)
            normalized = json_value(outcome.output)
            features = normalized.get("features") if isinstance(normalized, dict) else None
            if not isinstance(features, list):
                return (StepOutcome(False, None, outcome.trace, "batch output is not a FeatureCollection"),
                        {"status": "rejected", "reason_codes": ["invalid_batch_output"], "metrics": {}})
            size = len(canonical(features))
            if output_bytes + size > 64_000_000:
                return (StepOutcome(False, None, outcome.trace, "dataset output byte budget exceeded"),
                        {"status": "rejected", "reason_codes": ["dataset_output_budget_exceeded"],
                         "metrics": {"output_bytes": output_bytes}})
            output_bytes += size
            output_features.extend(features)
            input_count += len(batch.features)
            output_count += len(features)
            batch_count += 1
            cursor = batch.next_cursor if batch.next_cursor is not None else ref.count
        aggregate = {"status": "passed", "reason_codes": [], "metrics": {
            "batch_count": batch_count, "input_feature_count": input_count,
            "output_feature_count": output_count, "output_bytes": output_bytes,
            "batch_assessments": [item.get("metrics", {}) for item in batch_assessments]}}
        return StepOutcome(True, {"type": "FeatureCollection", "features": output_features,
                                  "metadata": metadata}, [], None), aggregate

    def _assess_requested_method(self, run, node, inputs):
        spec = _spec(run["query_spec"])
        logical_output = node.metadata.get("logical_output") or node.id
        operation = next((item for item in spec.operations if item.output == logical_output), None)
        if operation is None or operation.op not in {
            "spatial_nearest", "distance", "direct_distance", "geodesic_distance",
            "network_distance", "travel_time", "shortest_path", "service_area",
        }:
            return None
        goal = self._current_goal(run)
        measurement = goal.get("measurement") or {}
        requested = measurement.get("method")
        if operation.params.get("method") and not requested:
            return {"status": "unknown", "reason_codes": ["method_not_bound_to_goal"], "metrics": {}}
        if not requested:
            return {"status": "unknown", "reason_codes": ["method_selection_required"], "metrics": {}}
        aliases = {"planar": "direct_distance", "direct": "direct_distance",
                   "walking": "travel_time", "driving": "travel_time"}
        requested = aliases.get(str(requested).lower(), str(requested).lower())
        declared_method = operation.params.get("method")
        if declared_method:
            declared_method = aliases.get(str(declared_method).lower(), str(declared_method).lower())
            if declared_method != requested:
                return {"status": "unknown", "reason_codes": ["method_spec_conflict"], "metrics": {}}
        compatible_methods = {
            "spatial_nearest": {"direct_distance", "geodesic_distance"},
            "distance": {"direct_distance", "geodesic_distance"},
            "direct_distance": {"direct_distance"},
            "geodesic_distance": {"geodesic_distance"},
            "network_distance": {"network_distance"},
            "travel_time": {"travel_time"},
            "shortest_path": {"network_distance", "travel_time"},
            "service_area": {"network_distance", "travel_time"},
        }
        if requested not in compatible_methods.get(operation.op, set()):
            return {"status": "infeasible", "reason_codes": ["method_operation_mismatch"], "metrics": {}}
        from .feasibility import assess_feasibility
        from .methods import distance_method_catalog

        catalog = distance_method_catalog()
        contract = next((item for item in catalog if item.id == requested), None)
        if contract is None:
            return {"status": "unknown", "reason_codes": ["method_contract_unknown"], "metrics": {}}
        if not contract.execution_supported:
            return {"status": "unknown", "reason_codes": ["method_executor_unavailable"],
                    "metrics": {"method_id": contract.id}}
        if contract.crs_kind == "network":
            registry = getattr(self.data_context, "dataset_registry", None)
            if registry is None:
                return {"status": "unknown", "reason_codes": ["network_profile_unavailable"], "metrics": {}}
            network_name = operation.inputs.get("network")
            if isinstance(network_name, str) and network_name.startswith("$inputs."):
                network_name = network_name.removeprefix("$inputs.")
            network_ref = inputs.get(network_name)
            if isinstance(network_ref, dict) and set(network_ref) == {"dataset_ref"}:
                network_ref = network_ref["dataset_ref"]
            try:
                network_ref = registry.resolve_dataset(network_ref)
                metadata = registry.metadata(network_ref)
            except (ValueError, LookupError, OSError):
                return {"status": "unknown", "reason_codes": ["network_profile_unavailable"], "metrics": {}}
            network_contract = metadata.get("network") or {}
            if not network_contract.get("graph_version"):
                return {"status": "unknown", "reason_codes": ["graph_version_missing"], "metrics": {}}
            if network_contract.get("coverage") != "complete":
                return {"status": "unknown", "reason_codes": ["network_coverage_incomplete"], "metrics": {}}
            if network_contract.get("directed") is not False:
                return {"status": "unknown", "reason_codes": ["network_direction_unsupported"], "metrics": {}}
            expected_unit = {"network_distance": {"m", "meter", "meters"},
                             "travel_time": {"s", "sec", "seconds"}}[requested]
            if network_contract.get("cost_unit") not in expected_unit:
                return {"status": "unknown", "reason_codes": ["network_cost_unit_mismatch"], "metrics": {}}
            return {"status": "passed", "reason_codes": [], "metrics": {
                "method_id": contract.id, "graph_version": network_contract["graph_version"],
                "cost_unit": network_contract["cost_unit"]}}
        registry = getattr(self.data_context, "dataset_registry", None)
        if registry is None:
            return {"status": "unknown", "reason_codes": ["method_profile_unavailable"], "metrics": {}}
        from .profiling import profile_dataset

        profiles, extents, crss, crs_by_input = [], [], set(), {}
        for name, value in inputs.items():
            ref = (registry.resolve_dataset(value["dataset_ref"])
                   if isinstance(value, dict) and set(value) == {"dataset_ref"}
                   else registry.latest(name))
            profile = profile_dataset(ref, registry, {"mode": "exact"})
            profiles.append({"geometry_types": list(profile.geometry_types), "crs": profile.crs,
                             "feature_count": profile.total_count})
            crs_by_input[name] = profile.crs
            if profile.extent:
                extents.append(profile.extent)
            if profile.crs:
                crss.add(profile.crs)
        extent = ((min(item[0] for item in extents), min(item[1] for item in extents),
                   max(item[2] for item in extents), max(item[3] for item in extents)) if extents else None)
        if len(crss) > 1:
            return {"status": "unknown", "reason_codes": ["input_crs_mismatch"], "metrics": {}}
        if contract.crs_kind in {"projected", "geographic"}:
            role_crss = []
            for role in ("source", "target"):
                input_name = operation.inputs.get(role)
                if isinstance(input_name, str) and input_name.startswith("$inputs."):
                    input_name = input_name.removeprefix("$inputs.")
                role_crs = crs_by_input.get(input_name)
                if not role_crs:
                    return {"status": "unknown", "reason_codes": ["input_crs_unknown"], "metrics": {}}
                role_crss.append(role_crs)
            if role_crss[0] != role_crss[1]:
                return {"status": "unknown", "reason_codes": ["input_crs_mismatch"], "metrics": {}}
        for crs_param, input_role in (("source_crs", "source"), ("target_crs", "target")):
            declared_crs = operation.params.get(crs_param)
            input_name = operation.inputs.get(input_role)
            actual_input_crs = crs_by_input.get(input_name)
            if declared_crs and (not actual_input_crs or str(declared_crs) != actual_input_crs):
                return {"status": "unknown", "reason_codes": ["execution_crs_mismatch"], "metrics": {}}
        result = assess_feasibility({"operation": contract.operation, "extent": extent,
                                     "crs": next(iter(crss), None),
                                     "network_available": False},
                                    profiles, [contract])
        return {"status": "passed" if result.status == "feasible" else result.status,
                "reason_codes": list(result.reasons), "metrics": {"method_id": contract.id}}

    def _assess_requested_time(self, run, inputs):
        measurement = self._current_goal(run).get("measurement") or {}
        if not measurement.get("requires_current"):
            return None
        from datetime import datetime

        from .provenance import assess_temporal_compatibility, provenance_from_wire

        try:
            as_of = datetime.fromisoformat(str(measurement.get("as_of", "")).replace("Z", "+00:00"))
        except ValueError:
            return {"status": "unknown", "reason_codes": ["requested_time_unknown"], "metrics": {}}
        registry = getattr(self.data_context, "dataset_registry", None)
        if registry is None:
            return {"status": "unknown", "reason_codes": ["dataset_provenance_unavailable"], "metrics": {}}
        for name, value in inputs.items():
            ref = (registry.resolve_dataset(value["dataset_ref"])
                   if isinstance(value, dict) and set(value) == {"dataset_ref"}
                   else registry.latest(name))
            result = assess_temporal_compatibility(
                {"as_of": as_of, "requires_current": True},
                provenance_from_wire(registry.provenance(ref)))
            if result.status != "feasible":
                return {"status": result.status, "reason_codes": list(result.reasons),
                        "metrics": {"dataset_id": ref.id}}
        return {"status": "passed", "reason_codes": [], "metrics": {"inputs_checked": len(inputs)}}

    def _run_uncertainty(self, inputs):
        from .uncertainty import propagate_uncertainty

        registry = getattr(self.data_context, "dataset_registry", None)
        if registry is None:
            return _plain(propagate_uncertainty({}, {}, {}))
        missing = total_cells = 0
        exact = True
        try:
            from .profiling import profile_dataset

            for name, value in inputs.items():
                ref = (registry.resolve_dataset(value["dataset_ref"])
                       if isinstance(value, dict) and set(value) == {"dataset_ref"}
                       else registry.latest(name))
                if ref.count > 10_000:
                    exact = False
                    continue
                profile = profile_dataset(ref, registry, {"mode": "exact"})
                total_cells += profile.total_count * len(profile.fields)
                missing += sum(profile.null_counts.values()) + sum(profile.missing_counts.values())
        except (ValueError, LookupError, OSError):
            exact = False
        return _plain(propagate_uncertainty(
            {"missing_count": missing if exact else None,
             "total_count": total_cells if exact else None}, {}, {}))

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
                    assessments.append(OutcomeAssessment(
                        requirement_id, "satisfied" if passed else "unmet", evidence,
                        uncertainty=attempt.get("uncertainty") if attempt else None))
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
                    outcomes.append(OutcomeAssessment(
                        requirement_id, "satisfied" if passed else "unmet", evidence,
                        uncertainty=attempt.get("uncertainty") if attempt else None))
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
        try:
            temporal_assessment = self._assess_requested_time(run, inputs)
        except (ValueError, LookupError, OSError):
            temporal_assessment = {"status": "unknown", "reason_codes": ["dataset_provenance_unavailable"],
                                   "metrics": {}}
        if temporal_assessment is not None and temporal_assessment["status"] != "passed":
            return self._transition(run, "blocked", reason="temporal_compatibility_not_certified",
                                    coverage={item["requirement_id"]: "unmet"
                                              for item in self._current_goal(run)["requirements"]})
        try:
            method_assessment = self._assess_requested_method(run, node, inputs)
        except (ValueError, LookupError, OSError):
            method_assessment = {"status": "unknown", "reason_codes": ["method_profile_unavailable"],
                                 "metrics": {}}
        if method_assessment is not None and method_assessment["status"] != "passed":
            return self._transition(run, "blocked", reason="method_feasibility_not_certified",
                                    coverage={item["requirement_id"]: "unmet"
                                              for item in self._current_goal(run)["requirements"]})
        dataset_inputs = [(name, value["dataset_ref"]) for name, value in inputs.items()
                          if isinstance(value, dict) and set(value) == {"dataset_ref"}]
        if dataset_inputs:
            if len(dataset_inputs) != 1 or node.capability_name != "filter_features":
                return self._transition(run, "blocked", reason="dataset_operation_not_streaming_safe")
            dataset_name, dataset_ref = dataset_inputs[0]
            if not any(reference == f"$inputs.{dataset_name}" for reference in node.inputs.values()):
                return self._transition(run, "blocked", reason="dataset_reference_not_bound_to_step")
            registry = getattr(self.data_context, "dataset_registry", None)
            if registry is None:
                return self._transition(run, "blocked", reason="dataset_registry_unavailable")
            try:
                dataset_ref = registry.resolve_dataset(dataset_ref)
            except (ValueError, LookupError, OSError):
                return self._transition(run, "blocked", reason="dataset_reference_invalid")
            if dataset_ref.count > 256 * 256:
                return self._transition(run, "blocked", reason="dataset_step_budget_exceeded")
            try:
                first = registry.read_batch(dataset_ref, cursor=0, limit=256)
            except (ValueError, LookupError, OSError):
                return self._transition(run, "blocked", reason="dataset_batch_integrity_failure")
            execution_inputs = dict(inputs)
            execution_inputs[dataset_name] = {"type": "FeatureCollection",
                                              "features": list(first.features),
                                              "metadata": registry.metadata(dataset_ref)}
        else:
            execution_inputs = inputs
        if run.get("invocations", 0) >= self.policy.max_invocations:
            return self._transition(run, "blocked", reason="invocation_budget_exhausted")
        try:
            kwargs = self.port.arguments(node, initial_inputs=execution_inputs, state=state)
        except (ValueError, LookupError, RuntimeError):
            return self._transition(run, "blocked", reason="input_resolution_failed")
        assessment = evaluate_inputs(node, kwargs, self._current_goal(run))
        if assessment["status"] != "passed":
            return self._reject(run, node, assessment, "preconditions")
        if dataset_inputs and any(kwargs.get(key) is not None for key in ("sort_by", "limit", "offset")):
            return self._transition(run, "blocked", reason="dataset_filter_requires_global_ordering")
        attempt_id = str(uuid.uuid4())
        if not self._run_authorized(run, "execute"):
            return self._transition(run, "blocked", reason="authorization_revoked")
        run = self._transition(
            run, "running", active_attempt=attempt_id, invocations=run.get("invocations", 0) + 1
        )
        started = time.monotonic()
        try:
            if dataset_inputs:
                outcome, assessment = self._execute_dataset_filter_batches(
                    node, inputs, state, dataset_name, dataset_ref, registry,
                    self._current_goal(run), first,
                    run.get("submitted_at", run.get("created_at", time.time())) +
                    self.policy.deadline_seconds)
            else:
                outcome = self._execute_isolated(
                    node, inputs, state, attempt_id, run_id=run["run_id"],
                    runtime_version=run.get("runtime_versions", {}).get(node.id),
                )
            if outcome.success and not dataset_inputs:
                assessment = evaluate_output(node, kwargs, outcome.output, self._current_goal(run))
            elif not outcome.success:
                structured = outcome.structured_error if outcome else None
                reason = ("network_no_path" if isinstance(structured, dict)
                          and structured.get("code") == "network.no_path"
                          else "capability_execution_failed")
                assessment = {
                    "status": "rejected",
                    "reason_codes": [reason],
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
        if isinstance(assessment, dict):
            assessment["uncertainty"] = self._run_uncertainty(inputs)
            safe_metrics = {
                key: value for key, value in (assessment.get("metrics") or {}).items()
                if key in {"feature_count", "matched_count", "duration_seconds", "cost_usd"}
                and isinstance(value, (int, float))
            }
            safe_metrics["step_duration_seconds"] = time.monotonic() - started
            try:
                self.telemetry.record_assessment(safe_metrics)
            except Exception:
                self.telemetry_failures += 1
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
            "uncertainty": assessment.get("uncertainty"),
        }
        records = [
            ("attempts", attempt_id, record),
            ("observations", attempt_id, observation),
            ("assessments", attempt_id, assessment),
        ]
        try:
            self.telemetry.record_transition({
                "run_id": run["run_id"],
                "goal_id": self._current_goal(run).get("goal_id"),
                "plan_id": str(run["plan_revision"]),
                "attempt_id": attempt_id,
                "stage": "attempt",
                "status": assessment["status"],
                "issue_class": (assessment.get("reason_codes") or [None])[0],
            })
        except Exception:
            self.telemetry_failures += 1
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
        from .repair import assess_patch

        observation_id = str(uuid.uuid4())
        previous = [
            item for item in self.store.records(run["run_id"], "observations")
            if item.get("step_id") == node.id
            and item.get("plan_revision") == run.get("plan_revision")
        ]
        issue = assessment.get("reason_codes", ["unknown_issue"])[0]
        no_progress = False
        if previous and run.get("patch_count", 0) > 0:
            old_assessment = previous[-1].get("assessment", {})
            old_issue = (old_assessment.get("reason_codes") or ["unknown_issue"])[0]
            patch_assessment = assess_patch(
                {"goal_revision": self._current_goal(run)["revision"]},
                {"issues": [old_issue]},
                {"goal_revision": self._current_goal(run)["revision"], "issues": [issue]},
                {"issue_classes": [issue]},
            )
            no_progress = patch_assessment.action == "STOP"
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
            "blocked" if no_progress else "waiting_for_input",
            epoch=run["epoch"],
            records=records,
            probe_count=probe_count,
            reason="no_issue_progress" if no_progress else issue,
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
                ,
                self._manifest_record(run["payload"], plan, revision),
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
        with self._runner_lock() as acquired:
            if not acquired:
                raise ConflictError("An invocation is active")
            return self._clarify(run_id, question_id, expected_revision, answer)

    def _clarify(self, run_id, question_id, expected_revision, answer):
        run = self.get(run_id)
        if run["revision"] != expected_revision or run["state"] != "waiting_for_input":
            raise ConflictError("Stale clarification")
        if (run.get("question") or {}).get("question_id") != question_id:
            raise ConflictError("Unknown clarification question")
        self._check_payload(answer)
        if isinstance(answer, dict) and "slot" in answer:
            from .dialogue import apply_answer, build_question

            requirement_id = answer.get("requirement_id")
            goal = _plain(self._current_goal(run))
            requirement = next((item for item in goal["requirements"]
                                if item["requirement_id"] == requirement_id), None)
            if requirement is None or not isinstance(answer["slot"], str):
                raise ValueError("Clarification target is invalid")
            constraints = dict(requirement.get("constraints") or {})
            problem = {"goal_id": goal["goal_id"], "revision": goal["revision"],
                       "slots": constraints}
            question = build_question({"slot": answer["slot"],
                                       "requirement_id": requirement_id}, problem)
            amended = apply_answer(question, expected_revision,
                                   {"value": answer.get("value"), "unit": answer.get("unit")},
                                   problem)
            requirement["constraints"] = dict(constraints)
            requirement["constraints"].setdefault("clarified_slots", {})[answer["slot"]] = answer["value"]
            goal["revision"] = amended["revision"]
            if run.get("query_spec") is None:
                raise ValueError("Structured slot answer requires an existing plan")
            raw_spec = json.loads(canonical(run["query_spec"]))
            slot = answer["slot"]
            binding = (requirement.get("constraints") or {}).get("slot_bindings", {}).get(slot)
            if not isinstance(binding, dict) or set(binding) != {"operation", "parameter", "value_type"}:
                raise ValueError("Clarified slot has no explicit plan binding; provide a revised plan")
            operations = [op for op in raw_spec.get("operations", [])
                          if op.get("output") == binding["operation"]]
            if len(operations) != 1:
                raise ValueError("Clarification operation binding is ambiguous")
            params = operations[0].get("params", {})
            path = binding["parameter"]
            if isinstance(path, str):
                path = [path]
            if not isinstance(path, list) or not path or any(not isinstance(part, str) for part in path):
                raise ValueError("Clarification parameter binding is invalid")
            target = params
            for part in path[:-1]:
                if part not in target or not isinstance(target[part], dict):
                    raise ValueError("Clarification parameter binding is missing")
                target = target[part]
            parameter = path[-1]
            if parameter not in target:
                raise ValueError("Clarification parameter binding is missing")
            expected_type = binding["value_type"]
            value = answer["value"]
            if ((expected_type == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))))
                    or (expected_type == "string" and not isinstance(value, str))):
                raise ValueError("Clarification value type does not match binding")
            target[parameter] = value
            spec, plan = self._compile(raw_spec)
            validate_goal_plan(goal, spec)
            revision = run.get("plan_revision", 1) + 1
            data = query_spec_to_dict(spec)
            return self.store.commit_step(
                run_id, run["revision"], "running", epoch=run["epoch"],
                records=[("goals", str(goal["revision"]), goal),
                         ("clarifications", question_id,
                          {"requirement_id": requirement_id, "slot": answer["slot"],
                           "value": answer["value"], "goal_revision": goal["revision"]}),
                         ("plans", str(revision), {"plan_revision": revision,
                          "query_spec": data, "hash": fingerprint(data),
                          "parent": run.get("plan_revision")}),
                         self._manifest_record(run["payload"], plan, revision)],
                goal=goal, query_spec=data, plan_revision=revision, accepted={},
                runtime_versions=self._runtime_versions(plan),
                plan_hashes=[*run.get("plan_hashes", []), fingerprint(data)],
                question=None, reason=None,
                coverage={item["requirement_id"]: "unmet" for item in goal["requirements"]},
            )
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
            return self._apply_patch(run_id, answer["query_spec"], expected_revision)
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
                self._manifest_record(payload, plan, 1),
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

    def _provider_price(self, provider):
        model = getattr(provider, "model", None) or type(provider).__name__
        return self.policy.provider_pricing.get(model) or self.policy.provider_pricing.get("*")

    def _model_reservation_amount(self, value, provider):
        price = self._provider_price(provider)
        if price is None:
            return 0.0
        input_bytes = len(canonical(value))
        input_rate = price["input_usd_per_million"]
        output_rate = price["output_usd_per_million"]
        # Prompt bytes are a conservative input token upper bound. Output is bounded
        # by the provider adapters and reserved at their configured token ceiling.
        output_limit = getattr(provider, "max_output_tokens", 4096)
        return (input_bytes * input_rate + output_limit * output_rate) / 1_000_000

    def _reserve_model(self, run, value, provider=None):
        if run.get("model_calls", 0) >= self.policy.max_model_calls:
            raise ValueError("model_call_budget_exhausted")
        if len(canonical(value)) > self.policy.max_provider_input_bytes:
            raise ValueError("provider_input_budget_exhausted")
        price = self._provider_price(provider) if provider is not None else None
        if self.policy.max_provider_cost is not None and price is None:
            raise ValueError("provider_cost_unverifiable")
        reservation_id = f"model:{run['run_id']}:{run.get('model_calls', 0) + 1}"
        if self.budget_ledger is not None:
            amount = self._model_reservation_amount(value, provider) if price is not None else 0.0
            self.budget_ledger.reserve(
                f"{self.context_id}:{run['run_id']}",
                reservation_id,
                amount,
                max_invocations=self.policy.max_model_calls,
                max_cost=(self.policy.max_provider_cost if self.policy.max_provider_cost is not None
                          else 1e100),
                price_version=price.get("price_version") if price is not None else None,
            )
        return self._transition(run, run["state"], model_calls=run.get("model_calls", 0) + 1)

    def _settle_model(self, run, provider, result=None):
        if self.budget_ledger is None:
            return
        reservation_id = f"model:{run['run_id']}:{run.get('model_calls', 0)}"
        price = self._provider_price(provider) if provider is not None else None
        raw_usage = getattr(result, "usage", None)
        if raw_usage is None:
            raw_usage = getattr(provider, "last_usage", None)
        raw_usage = raw_usage if isinstance(raw_usage, dict) else {}
        input_tokens = raw_usage.get("input_tokens", raw_usage.get("prompt_tokens"))
        output_tokens = raw_usage.get("output_tokens", raw_usage.get("completion_tokens"))
        if type(input_tokens) is not int or input_tokens < 0:
            input_tokens = None
        if type(output_tokens) is not int or output_tokens < 0:
            output_tokens = None
        if price is not None and input_tokens is not None and output_tokens is not None:
            actual_cost = (
                input_tokens * price["input_usd_per_million"]
                + output_tokens * price["output_usd_per_million"]
            ) / 1_000_000
        elif price is not None:
            # Missing usage is settled at the full reserved ceiling, never as $0.
            actual_cost = self.budget_ledger.reserved_amount(reservation_id)
        else:
            actual_cost = None
        self.budget_ledger.settle(
            reservation_id, actual_cost, input_tokens=input_tokens,
            output_tokens=output_tokens,
            price_version=price.get("price_version") if price is not None else None,
        )

    def _auto_repair(self, run):
        from .contracts import PlanPatch
        from .decision_policy import choose_next_action
        from .evidence import build_evidence, provider_projection
        from .providers import DecisionRequest

        question = run.get("question") or {}
        if self.decision_provider is not None and not self._run_authorized(run, "provider"):
            return self._transition(run, "blocked", reason="provider_authorization_revoked")
        observation_id = question.get("question_id")
        if run.get("judged_observation") == observation_id:
            return run
        if run.get("patch_count", 0) >= self.policy.max_patches:
            return self._transition(run, "blocked", reason="patch_budget_exhausted")
        assessments = self.store.records(run["run_id"], "assessments")
        packet = build_evidence(
            run={**run, "observation_id": observation_id,
                 "goal_revision": self._current_goal(run)["revision"]},
            assessments=assessments[-20:],
            profiles=self.data_context.profile(self.artifacts.get(run["payload"]["inputs"])).get("layers", []),
            affected_requirements=[item["requirement_id"] for item in self._current_goal(run)["requirements"]],
        )
        evidence = provider_projection(packet)
        evidence["observation_id"] = observation_id
        evidence["step_id"] = run.get("rejected_step")
        observations = self.store.records(run["run_id"], "observations")
        current_observation = next((item for item in reversed(observations)
                                    if item.get("observation_id") == observation_id), None)
        current_assessment = (current_observation or {}).get("assessment")
        policy_input = dict(current_assessment or {})
        if not policy_input:
            policy_input = {"status": "rejected", "reason_codes": [run.get("reason") or "evidence_missing"]}
        if run.get("reason") == "coverage_unknown":
            policy_input["status"] = "unknown"
            policy_input.setdefault("reason_codes", []).append("coverage_unknown")
        policy_decision = choose_next_action(
            policy_input,
            allow_partial=self.policy.allow_partial,
        )
        deterministic_id = str(uuid.uuid4())
        run = self.store.commit_step(
            run["run_id"], run["revision"], run["state"], epoch=run["epoch"],
            records=[("decisions", deterministic_id, {
                "action": policy_decision.action, "provider": policy_decision.provider,
                "rationale": policy_decision.rationale, "evidence_ref": observation_id,
                "goal_revision": self._current_goal(run)["revision"],
                "plan_revision": run.get("plan_revision"),
            })],
        )
        if policy_decision.action == "STOP":
            return self._transition(run, "blocked", reason=policy_decision.rationale)
        if policy_decision.action == "ASK_USER":
            return self._transition(run, "waiting_for_input", reason=policy_decision.rationale,
                                    question={"question_id": observation_id,
                                              "kind": "clarification",
                                              "evidence_ref": observation_id})
        if policy_decision.action == "PARTIAL":
            if not self.policy.allow_partial:
                return self._transition(run, "blocked", reason="partial_not_allowed")
            return self._transition(run, "partially_succeeded", reason=policy_decision.rationale)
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
            "preferences": self.get_preferences(run["payload"]["conversation_id"])
            if run.get("payload", {}).get("conversation_id") else {},
        }
        try:
            if not self._run_authorized(run, "provider"):
                return self._transition(run, "blocked", reason="provider_authorization_revoked")
            projected_context = self._provider_projection({**context, **evidence})
            request = DecisionRequest(
                str(uuid.uuid4()), observation_id, projected_context,
                {
                    "PATCH_PLAN": "Request a bounded plan repair preserving all goal constraints",
                    "ASK_USER": "Obtain missing data or clarify the goal",
                    "ABSTAIN": "Evidence is insufficient to choose a repair",
                },
            )
            run = self._reserve_model(run, {"context": context, "evidence": evidence},
                                      self.decision_provider)
            decision = None
            try:
                decision = self.decision_provider.evaluate(request)
            finally:
                self._settle_model(run, self.decision_provider, decision)
            current = self.get(run["run_id"])
            if current["state"] == "cancel_requested":
                return self._transition(current, "cancelled", reason="cancelled_after_decision")
            if time.time() - run.get("submitted_at", time.time()) > self.policy.deadline_seconds:
                return self._transition(current, "blocked", reason="deadline_exceeded")
            model_action = {"PATCH_PLAN": "PATCH", "ASK_USER": "ASK_USER"}.get(decision.selected)
            model_policy = choose_next_action(
                {"status": "needs_decision", "reason_codes": [policy_decision.rationale]},
                allow_partial=self.policy.allow_partial, model_suggestion=model_action,
            )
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
            if model_policy.action == "ASK_USER":
                return self._transition(run, "waiting_for_input", reason="model_requested_clarification",
                                        question={"question_id": observation_id,
                                                  "kind": "clarification",
                                                  "evidence_ref": observation_id})
            if model_policy.action != "PATCH":
                return run
            if not self._run_authorized(run, "provider"):
                return self._transition(run, "blocked", reason="provider_authorization_revoked")
            run = self._reserve_model(
                run, {"context": context, "evidence": evidence, "goal": self._current_goal(run)},
                self.planning_provider,
            )
            proposal = None
            try:
                proposal = self.planning_provider.propose(
                    self._goal_contract(self._current_goal(run)),
                    self._provider_projection(context),
                    self._provider_projection(evidence),
                )
            finally:
                self._settle_model(run, self.planning_provider)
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

    def prepare_effect(self, run_id, intent):
        run = self.get(run_id)
        authorization = self._effect_authorization(run, intent)
        from .effects import prepare_effect

        return prepare_effect(self.store, run_id, intent, authorization)

    def dispatch_effect(self, run_id, effect_id, exporter):
        run = self.get(run_id)
        intent = self._effect_intent(run_id, effect_id)
        authorization = self._effect_authorization(run, intent)
        from .effects import dispatch_private_export

        return dispatch_private_export(
            self.store, run_id, effect_id, authorization, exporter
        )

    def reconcile_effect(self, run_id, effect_id, *, resolution):
        run = self.get(run_id)
        intent = self._effect_intent(run_id, effect_id)
        authorization = self._effect_authorization(run, intent)
        from .effects import reconcile_effect

        return reconcile_effect(self.store, run_id, effect_id, resolution=resolution,
                                authorization=authorization)

    def _effect_intent(self, run_id, effect_id):
        rows = self.store.records(run_id, "effects")
        current = next((row for row in reversed(rows) if row.get("effect_id") == effect_id), None)
        if current is None or not isinstance(current.get("intent"), dict):
            raise KeyError(effect_id)
        return current["intent"]

    def _effect_authorization(self, run, intent):
        from .effects import EffectAuthorization

        resource = intent.get("artifact_ref") if isinstance(intent, dict) else None
        principal = run.get("payload", {}).get("principal_id")
        destination = intent.get("destination_scope") if isinstance(intent, dict) else None
        authorizer = getattr(self, "action_authorizer", None)
        run_allowed = self._run_authorized(run, "export")
        accepted_refs = set()
        for value in (run.get("accepted") or {}).values():
            manifest = value.get("artifact") if isinstance(value, dict) else None
            if (isinstance(manifest, dict)
                    and manifest.get("context_id") == self.context_id
                    and isinstance(manifest.get("sha256"), str)
                    and len(manifest["sha256"]) == 64
                    and all(char in "0123456789abcdef" for char in manifest["sha256"])):
                accepted_refs.add(manifest["sha256"])
        target_in_scope = isinstance(resource, str) and resource in accepted_refs
        target_allowed = bool(
            authorizer and destination == self.context_id and target_in_scope
            and authorizer.authorize(principal, self.context_id, "export", resource).allowed
        )
        if not run_allowed or not target_allowed:
            raise PermissionError("effect authorization denied for run scope or artifact")
        return EffectAuthorization(True, "granted", self.context_id, resource)
