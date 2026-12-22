"""Transport-neutral application facade shared by API and Python callers."""

from __future__ import annotations


class AnalysisApplicationError(RuntimeError):
    def __init__(self, code: str, message: str, status_code: int):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class AnalysisApplication:
    """Thin orchestration facade; run service remains authoritative for execution."""

    schema_version = 1

    def __init__(self, service, *, scope=None, principal=None, enforce_authorization=True):
        self._service = service
        self.scope = scope or getattr(service, "context_id", None)
        self.principal = principal
        self.enforce_authorization = enforce_authorization

    def _authorize(self, action: str, run_id: str | None = None):
        if self.scope != getattr(self._service, "context_id", None):
            raise AnalysisApplicationError("scope_denied", "Analysis scope denied", 403)
        if not self.enforce_authorization:
            return
        authorizer = getattr(self._service, "action_authorizer", None)
        if authorizer is None or not authorizer.authorize(self.principal, self.scope, action).allowed:
            raise AnalysisApplicationError("action_denied", "Analysis action denied", 403)
        if run_id is not None:
            run = self._service.get(run_id)
            resources = (run.get("payload") or {}).get("authorized_resources", ())
            if any(not authorizer.authorize(self.principal, self.scope, action, resource).allowed
                   for resource in resources):
                raise AnalysisApplicationError("resource_denied", "Analysis resource denied", 403)

    def require_action(self, action: str):
        """Validate host grants without exposing the underlying authorizer or service."""
        self._authorize(action)

    def submit(self, query=None, inputs=None, **options):
        self._authorize("execute")
        if query is None:
            query = options.pop("query", None)
        if inputs is None:
            inputs = options.pop("inputs", None)
        # Persist the host-authenticated identity so later worker actions are
        # authorized against the same principal as the initial submit.
        if self.principal is not None:
            options["principal_id"] = self.principal
        result = self._service.submit(query=query, inputs=inputs, **options)
        return {**result, "schema_version": self.schema_version}

    def get(self, run_id):
        self._authorize("read", run_id)
        return {**self._service.get(run_id), "schema_version": self.schema_version}

    def result(self, run_id):
        self._authorize("export", run_id)
        return {**self._service.result(run_id), "schema_version": self.schema_version}

    def events(self, run_id, *, after=0, limit=100):
        self._authorize("export", run_id)
        events = self._service.store.list_events(run_id, after=after, limit=limit)
        cursor = events[-1].get("sequence", after) if events else after
        return {"schema_version": self.schema_version, "events": events, "next_cursor": cursor}

    def clarify(self, run_id, **values):
        self._authorize("execute", run_id)
        return self._service.clarify(run_id, **values)

    def revise_goal(self, run_id, expected_revision, amendment):
        self._authorize("execute", run_id)
        return self._service.revise_goal(run_id, expected_revision, amendment)

    def cancel(self, run_id):
        self._authorize("cancel", run_id)
        return self._service.cancel(run_id)

    def pin_run(self, run_id, pinned=True):
        self._authorize("execute", run_id)
        return self._service.pin_run(run_id, pinned)

    def save_preferences(self, conversation_id, preferences, *, opt_out=False):
        self._authorize("execute")
        return self._service.save_preferences(conversation_id, preferences, opt_out=opt_out)

    def get_preferences(self, conversation_id):
        self._authorize("read")
        return self._service.get_preferences(conversation_id)

    def delete_preferences(self, conversation_id):
        self._authorize("execute")
        return self._service.delete_preferences(conversation_id)

    def process_next(self, run_id):
        self._authorize("execute", run_id)
        return self._service.process_next(run_id)

    @property
    def has_decision_pipeline(self):
        return bool(self._service.decision_provider and self._service.planning_provider)
