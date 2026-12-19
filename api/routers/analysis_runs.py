"""Opt-in adaptive run transport; scope is supplied by a trusted server dependency."""

import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.responses import JSONResponse

from api.support import json_safe


def _check_scope(request: Request):
    _service(request)


router = APIRouter(prefix="/analysis-runs", dependencies=[Depends(_check_scope)])


def _bounded_object(value):
    pending = [(value, 0)]
    count = 0
    while pending:
        item, depth = pending.pop()
        count += 1
        if depth > 16 or count > 100000:
            raise ValueError("Input structure exceeds limit")
        if isinstance(item, dict):
            pending.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, list):
            pending.extend((v, depth + 1) for v in item)
    if len(json.dumps(value, allow_nan=False).encode()) > 2 * 1024 * 1024:
        raise ValueError("Input exceeds byte limit")
    return value


class GoalRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirement_id: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=2000)
    mandatory: bool = True
    constraints: dict[str, Any] = Field(default_factory=dict)

    @field_validator("constraints")
    @classmethod
    def bounded_constraints(cls, value):
        return _bounded_object(value)


class GoalSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original_query: str = Field(min_length=1, max_length=20000)
    requirements: list[GoalRequirement] = Field(min_length=1, max_length=32)
    measurement: dict[str, Any] = Field(default_factory=dict)

    @field_validator("measurement")
    @classmethod
    def bounded_measurement(cls, value):
        return _bounded_object(value)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=20000)
    inputs: dict[str, Any]
    goal: GoalSubmission | None = None
    conversation_id: str | None = Field(default=None, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")

    @field_validator("goal")
    @classmethod
    def bounded_goal(cls, value):
        if value is not None:
            _bounded_object(value.model_dump())
        return value

    @field_validator("query")
    @classmethod
    def nonempty_query(cls, value):
        if not value.strip():
            raise ValueError("Query must not be blank")
        return value

    @field_validator("inputs")
    @classmethod
    def bounded_inputs(cls, value):
        return _bounded_object(value)


class Clarification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str
    expected_revision: int = Field(ge=0)
    answer: dict[str, Any]

    @field_validator("answer")
    @classmethod
    def bounded_answer(cls, value):
        return _bounded_object(value)


class ConversationPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")
    preferences: dict[str, str] = Field(default_factory=dict)
    opt_out: bool = False

    @field_validator("preferences")
    @classmethod
    def bounded_preferences(cls, value):
        allowed = {"preferred_unit", "preferred_language", "preferred_output_format"}
        if set(value) - allowed or len(value) > 3 or any(not item or len(item) > 80 for item in value.values()):
            raise ValueError("Invalid preferences")
        return value


class GoalRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=0)
    requirements: list[GoalRequirement] = Field(min_length=1, max_length=32)
    query_spec: dict[str, Any]

    @field_validator("query_spec")
    @classmethod
    def bounded_spec(cls, value):
        return _bounded_object(value)


def _service(request: Request):
    svc = request.app.state.adaptive_service
    scope = getattr(request.state, "adaptive_context_id", None)
    if not scope or scope != svc.context_id:
        raise HTTPException(403, "Adaptive context access denied.")
    return svc


def _call(fn, *args, **kwargs):
    try:
        return json_safe(fn(*args, **kwargs))
    except KeyError:
        raise HTTPException(404, "Run not found.") from None
    except ValueError:
        raise HTTPException(409, "Run state or revision conflicts with this operation.") from None
    except Exception:
        raise HTTPException(500, "Adaptive operation failed.") from None


@router.post("", status_code=202)
def submit(
    request: Request,
    body: Submission,
    idempotency_key: str | None = Header(default=None, max_length=200),
):
    options = {"query": body.query, "inputs": body.inputs, "idempotency_key": idempotency_key,
               "conversation_id": body.conversation_id}
    if body.goal is not None:
        options["goal"] = _bounded_object(body.goal.model_dump())
    return _call(_service(request).submit, **options)


@router.get("/{run_id}")
def detail(request: Request, run_id: str):
    return _call(_service(request).get, run_id)


@router.get("/{run_id}/events")
def events(
    request: Request,
    run_id: str,
    after: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
):
    svc = _service(request)
    _call(svc.get, run_id)
    return _call(svc.store.list_events, run_id, after=after, limit=limit)


@router.get("/{run_id}/result")
def result(request: Request, run_id: str):
    svc = _service(request)
    _call(svc.get, run_id)
    return _call(svc.result, run_id)


@router.get("/{run_id}/artifacts/{artifact_id}")
def download_artifact(request: Request, run_id: str, artifact_id: str):
    from smart_spatial_system.adaptive.outputs import load_artifact

    svc = _service(request)
    value, filename, media_type = _call(load_artifact, svc, run_id, artifact_id)
    return JSONResponse(
        value,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{run_id}/clarifications", status_code=202)
def clarify(request: Request, run_id: str, body: Clarification):
    svc = _service(request)
    _call(svc.get, run_id)
    return _call(svc.clarify, run_id, **body.model_dump())


@router.post("/{run_id}/goal-revisions", status_code=202)
def revise_goal(request: Request, run_id: str, body: GoalRevision):
    svc = _service(request)
    amendment = {"requirements": [item.model_dump() for item in body.requirements],
                 "query_spec": body.query_spec}
    return _call(svc.revise_goal, run_id, body.expected_revision, amendment)


@router.post("/{run_id}/cancellation", status_code=202)
def cancel(request: Request, run_id: str):
    svc = _service(request)
    _call(svc.get, run_id)
    return _call(svc.cancel, run_id)


@router.put("/conversations/preferences")
def save_preferences(request: Request, body: ConversationPreferences):
    svc = _service(request)
    return _call(svc.save_preferences, body.conversation_id, body.preferences, opt_out=body.opt_out) or {"saved": not body.opt_out}


@router.get("/conversations/{conversation_id}/preferences")
def get_preferences(request: Request, conversation_id: str):
    svc = _service(request)
    return _call(svc.get_preferences, conversation_id)


@router.delete("/conversations/{conversation_id}/preferences")
def delete_preferences(request: Request, conversation_id: str):
    svc = _service(request)
    return {"deleted": _call(svc.delete_preferences, conversation_id)}
