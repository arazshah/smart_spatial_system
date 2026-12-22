"""
FastAPI API for Smart Spatial System.

This module owns the HTTP application factory, CORS setup, service wiring,
and API router registration.

Run:
    uvicorn api.main:app --reload
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

# Hosted workers receive a fixed environment from the trusted process supervisor.
if not os.environ.get("SMART_SPATIAL_CONTEXT_ROOT"):
    load_dotenv()

import logging
import tomllib
from collections.abc import Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth import require_api_key
from api.host_integration import classify_operation
from api.routers.data_source_connectors import router as data_source_connectors_router
from api.routers.data_sources import router as data_sources_router
from api.routers.plugins_settings import router as plugins_settings_router
from api.routers.projects import router as projects_router
from api.routers.query_planner import router as query_planner_router
from api.routers.requests_outputs import router as requests_outputs_router
from api.routers.system import router as system_router
from api.routers.uploads import router as uploads_router
from api.routers.weights import router as weights_router
from orchestrator.service import OrchestratorService, OrchestratorServiceConfig


def _package_version() -> str:
    """
    Version reported by the API and its OpenAPI docs.

    Read from the installed distribution rather than hardcoded, so the two
    cannot drift apart - they already had, with pyproject at 0.2.0 and the
    API still announcing 0.1.0. A checkout that was never pip-installed has
    no distribution metadata, so fall back to reading pyproject.toml, and
    only then give up.
    """
    try:
        return package_version("smart_spatial_system")
    except PackageNotFoundError:
        pass

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    try:
        with pyproject.open("rb") as handle:
            return str(tomllib.load(handle)["project"]["version"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "0.0.0+unknown"


@dataclass(frozen=True)
class APIConfig:
    """
    FastAPI application config.

    For frontend development, default CORS allows localhost React/Vite ports.
    In production, restrict allowed_origins.
    """

    title: str = "Smart Spatial System API"
    version: str = field(default_factory=_package_version)
    description: str = "MVP API for natural geospatial query execution."

    allow_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )
    allow_credentials: bool = True
    allow_methods: tuple[str, ...] = ("*",)
    allow_headers: tuple[str, ...] = ("*",)

    # When set, every route except "/" and "/health" requires the matching
    # X-API-Key header (see api/auth.py). Defaults to the SMART_SPATIAL_API_KEY
    # env var; leave both unset to keep the API open (local dev, or a
    # deployment that has not opted in yet).
    api_key: str | None = field(default_factory=lambda: os.environ.get("SMART_SPATIAL_API_KEY") or None)


logger = logging.getLogger(__name__)

# Env vars that make the LLM client usable; see orchestrator's LLM client.
_LLM_KEY_ENV_VARS = ("LLM_API_KEY", "AVALAI_API_KEY", "OPENAI_API_KEY")


def warn_if_unauthenticated(
    api_key: str | None,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """
    Build the startup warning for an API with no key configured.

    Leaving SMART_SPATIAL_API_KEY unset is a legitimate choice for local
    development, so this warns rather than refusing to start. But it used
    to do so silently, which is how an instance reaches the public
    internet with every endpoint open without anyone noticing.

    The warning escalates when an LLM key is also configured, because that
    combination is not just an access problem - anyone who finds the host
    can spend the deployer's LLM credit.

    Returns the message (also logged), or None when a key is set.
    """
    if api_key:
        return None

    source_env = env if env is not None else os.environ
    message = (
        "SMART_SPATIAL_API_KEY is not set - every endpoint except / and "
        "/health is unauthenticated. Do not expose this instance beyond "
        "localhost or a trusted network. See docs/DEPLOYMENT.md."
    )

    configured_llm_vars = [name for name in _LLM_KEY_ENV_VARS if source_env.get(name)]
    if configured_llm_vars:
        message += (
            " An LLM API key is also configured ("
            + ", ".join(configured_llm_vars)
            + "), so anyone who can reach this instance can spend that credit."
        )

    logger.warning(message)
    return message


def create_app(
    *,
    service: OrchestratorService | None = None,
    service_config: OrchestratorServiceConfig | None = None,
    api_config: APIConfig | None = None,
    auth_dependency: Callable | None = None,
    policy_dependency: Callable | None = None,
    adaptive_service: object | None = None,
    adaptive_access_dependency: Callable | None = None,
    adaptive_authorizer: object | None = None,
    adaptive_scheduler: object | None = None,
    adaptive_services: dict | None = None,
    legacy_admission_context: str | None = None,
    run_adaptive_dispatcher: bool = True,
) -> FastAPI:
    """
    Create FastAPI app.

    Tests can inject a service with tmp_path weights.
    Production/dev can use default config.
    """
    final_api_config = api_config or APIConfig()
    if adaptive_service is not None and adaptive_access_dependency is None:
        raise ValueError("Adaptive execution requires an explicit access dependency.")
    if adaptive_service is not None and not callable(getattr(adaptive_authorizer, "authorize", None)):
        raise ValueError("Adaptive execution requires a host action authorizer.")
    adaptive_service_map = adaptive_services or (
        {adaptive_service.context_id: adaptive_service} if adaptive_service is not None else {}
    )
    if adaptive_service is not None and (
        adaptive_service.context_id not in adaptive_service_map
        or any(scope != svc.context_id for scope, svc in adaptive_service_map.items())
    ):
        raise ValueError("Every adaptive worker must have a trusted context binding.")
    if adaptive_service is not None and adaptive_scheduler is None:
        from smart_spatial_system.adaptive.scheduler import Scheduler

        store = getattr(adaptive_service, "store", None)
        path = getattr(store, "path", getattr(adaptive_service, "_store_path", ":memory:"))
        adaptive_scheduler = Scheduler(
            ":memory:" if path == ":memory:" else str(path) + ".queue.sqlite"
        )
    for candidate in adaptive_service_map.values():
        candidate.action_authorizer = adaptive_authorizer
        candidate.require_action_authorizer = True
        candidate.scheduler = adaptive_scheduler

    @asynccontextmanager
    async def lifespan(app):
        dispatcher = None
        if (adaptive_service is not None and run_adaptive_dispatcher
                and callable(getattr(adaptive_service, "process_next", None))):
            from smart_spatial_system.adaptive.dispatcher import AdaptiveDispatcher

            dispatcher = AdaptiveDispatcher(
                adaptive_service, scheduler=adaptive_scheduler, services=adaptive_services
            )
            app.state.adaptive_dispatcher = dispatcher
            dispatcher.start()
        try:
            yield
        finally:
            if dispatcher is not None:
                dispatcher.stop()

    app = FastAPI(
        title=final_api_config.title,
        version=final_api_config.version,
        description=final_api_config.description,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(final_api_config.allow_origins),
        allow_credentials=final_api_config.allow_credentials,
        allow_methods=list(final_api_config.allow_methods),
        allow_headers=list(final_api_config.allow_headers),
    )

    app.state.service = service or OrchestratorService(
        service_config or OrchestratorServiceConfig()
    )
    app.state.adaptive_scheduler = adaptive_scheduler
    app.state.legacy_admission_context = (
        legacy_admission_context
        or (adaptive_service.context_id if adaptive_service is not None else None)
    )
    app.state.api_key = final_api_config.api_key
    if auth_dependency is None:
        warn_if_unauthenticated(final_api_config.api_key)

    protected = [Depends(require_api_key)]
    if auth_dependency is not None:
        protected.append(Depends(auth_dependency))
    if policy_dependency is not None:
        protected.append(Depends(classify_operation))
        protected.append(Depends(policy_dependency))
    if adaptive_service is not None:
        from smart_spatial_system.adaptive.access import guard_runtime_mutation

        protected.append(Depends(guard_runtime_mutation))

    # "/" and "/health" stay open for monitoring/load-balancer liveness checks.
    app.include_router(system_router)
    app.include_router(projects_router, dependencies=protected)
    app.include_router(uploads_router, dependencies=protected)
    app.include_router(data_sources_router, dependencies=protected)
    app.include_router(data_source_connectors_router, dependencies=protected)
    app.include_router(plugins_settings_router, dependencies=protected)
    app.include_router(requests_outputs_router, dependencies=protected)
    app.include_router(weights_router, dependencies=protected)
    app.include_router(query_planner_router, dependencies=protected)
    if adaptive_service is not None:
        from api.routers.analysis_runs import router as analysis_runs_router

        app.state.adaptive_service = adaptive_service
        app.state.adaptive_authorizer = adaptive_authorizer
        app.state.adaptive_scheduler = adaptive_scheduler
        app.state.adaptive_dispatcher_external = not run_adaptive_dispatcher
        app.include_router(
            analysis_runs_router,
            dependencies=[*protected, Depends(adaptive_access_dependency)],
        )

    return app


app = create_app()
