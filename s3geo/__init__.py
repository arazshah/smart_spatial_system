"""
s3geo

Public entry point for this package: a one-call natural-language query
(`s3geo.query`), plus the building blocks it wires up, re-exported here so
`import s3geo` is enough on its own - no need to know the underlying
pipeline lives in `orchestrator.*` to reach it.

    import s3geo

    result = s3geo.query(
        "For every station, find amenity points within 300 meters, "
        "reproject to a metric CRS first.",
        layers={"stations": stations_gdf, "amenity": amenity_gdf},
    )

    result.goal          # str - the LLM-identified analysis goal
    result.operations    # list[str] - operation names, in execution order
    result.output        # the final DAG output

For finer-grained control than a single `query()` call - inspecting a
plan before executing it, resolving a specific plugin capability, using a
different LLM client - the same classes `query()` uses internally are
available directly as `s3geo.<Name>`:

    registry = s3geo.registry()                    # CapabilityRegistry, all plugins loaded
    spec = s3geo.LLMQuerySpecGenerator(s3geo.OpenAICompatibleLLMClient()).generate(
        "buffer the sites by 100 meters", context={}, system_hints="",
    )
    plan = s3geo.DeterministicPlanner().build(spec)
    result = s3geo.DagExecutor(s3geo.RegistryCapabilityResolver(registry)).execute(
        plan, initial_inputs={"sites": sites_geojson},
    )

The root re-exports stable names from the orchestration, planning, adaptive,
and storage public surfaces. The same source class/function objects are
re-exported; the facade does not create copies. Namespaces remain available
for grouped access (`s3geo.orchestrator`, `.planning`, `.adaptive`, and
`.storage`). Dynamic plugin capabilities are resolved through `registry()`.
Private helpers are not part of this facade.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import orchestrator as orchestrator
import orchestrator.planning as planning
from orchestrator.capability_registry import CapabilityRegistry
from orchestrator.planning.capability_resolver import (
    CapabilityResolutionError as CapabilityResolutionError,
)
from orchestrator.planning.capability_resolver import RegistryCapabilityResolver
from orchestrator.planning.dag_executor import DagExecutionError as DagExecutionError
from orchestrator.planning.dag_executor import DagExecutor
from orchestrator.planning.input_data_extent import (
    InputDataExtent,
    derive_input_data_extent,
)
from orchestrator.planning.input_layers import InputLayer as InputLayer
from orchestrator.planning.input_layers import describe_input_layers
from orchestrator.planning.llm_spec_generator import (
    LLMQuerySpecGenerator,
    OpenAICompatibleLLMClient,
    SpecGenerationAttempt,
    query_spec_to_dict,
)
from orchestrator.planning.llm_spec_generator import (
    LLMSpecGenerationError as LLMSpecGenerationError,
)
from orchestrator.planning.llm_spec_generator import StaticLLMClient as StaticLLMClient
from orchestrator.planning.planner import DeterministicPlanner, PlannerConfig
from orchestrator.planning.planner import PlanningError as PlanningError

from . import adaptive, storage

for _source in (orchestrator, planning):
    for _name in _source.__all__:
        globals()[_name] = getattr(_source, _name)

__all__ = list(dict.fromkeys([
    "analyze",
    "AnalysisApplication",
    "query",
    "registry",
    "S3GeoResult",
    "S3GeoExecutionError",
    "InputDataExtent",
    "InputLayer",
    "describe_input_layers",
    "SpecGenerationAttempt",
    # Planning pipeline classes `query()` wires up internally - re-exported
    # so they are reachable as `s3geo.<Name>` without importing orchestrator.
    "CapabilityRegistry",
    "DeterministicPlanner",
    "PlannerConfig",
    "DagExecutor",
    "RegistryCapabilityResolver",
    "LLMQuerySpecGenerator",
    "OpenAICompatibleLLMClient",
    "StaticLLMClient",
    # Errors `query()` (and the manual pipeline above) can raise.
    "LLMSpecGenerationError",
    "PlanningError",
    "DagExecutionError",
    "CapabilityResolutionError",
    "orchestrator",
    "planning",
    "adaptive",
    "storage",
    "derive_input_data_extent",
    "query_spec_to_dict",
    *orchestrator.__all__,
    *planning.__all__,
    *adaptive.__all__,
    *storage.__all__,
]))


def __getattr__(name: str):
    if name in adaptive.__all__:
        value = getattr(adaptive, name)
    elif name in storage.__all__:
        value = getattr(storage, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))


@dataclass(frozen=True)
class S3GeoResult:
    """
    Result of a single s3geo.query() call.

    goal:
        The LLM-identified analysis goal (QuerySpec.goal).
    operations:
        Names of the operations the plan executed, in order
        (QuerySpec.operations[i].op).
    output:
        The final DAG output - the same object the plan's last operation
        produced.
    input_data_extent:
        What query() measured from the input layers and told the planner:
        combined WGS84 extent, the projected CRS it suggested for metric
        work (suggested_crs), and any caveats (notes - e.g. the extent
        spans several UTM zones). None when nothing could be derived
        (pyproj missing, a layer with an unknown CRS, no geometry).
    query_spec:
        The validated, normalized QuerySpec that was planned and executed,
        as a plain dict - every operation's params (thresholds, where
        clauses, CRS values) included.
    plan:
        The accepted plan exactly as the LLM returned it (parsed JSON,
        before normalization).
    generation_attempts:
        Every LLM plan generated for this result, oldest first
        (SpecGenerationAttempt: number, plan, raw_response, error). Rejected
        attempts carry the validator's message in .error; the last one is
        the accepted plan (error=None). attempt_count / repaired summarize
        it, so first-attempt and after-repair success can be reported
        separately.
    """

    goal: str
    operations: list[str]
    output: Any
    input_data_extent: InputDataExtent | None = None
    query_spec: dict[str, Any] | None = None
    plan: dict[str, Any] | None = None
    generation_attempts: tuple[SpecGenerationAttempt, ...] = field(default_factory=tuple)

    @property
    def attempt_count(self) -> int:
        """LLM plans generated for this result: 1 = accepted first time."""
        return len(self.generation_attempts)

    @property
    def repaired(self) -> bool:
        """True if the accepted plan came from a repair attempt."""
        return len(self.generation_attempts) > 1


class S3GeoExecutionError(RuntimeError):
    """
    Raised by query() when the plan was generated and built but failed
    during DAG execution. A RuntimeError subclass, so existing
    ``except RuntimeError`` handlers still catch it; it also carries the
    plan that failed:

    query_spec / plan / generation_attempts:
        Same meaning as on S3GeoResult.
    """

    def __init__(
        self,
        message: str,
        *,
        query_spec: dict[str, Any] | None = None,
        plan: dict[str, Any] | None = None,
        generation_attempts: tuple[SpecGenerationAttempt, ...] = (),
    ) -> None:
        super().__init__(message)
        self.query_spec = query_spec
        self.plan = plan
        self.generation_attempts = tuple(generation_attempts)


def registry(*, tolerant: bool = True) -> CapabilityRegistry:
    """
    Build a CapabilityRegistry with every discoverable plugin loaded -
    the same call query() makes internally, exposed directly for callers
    who want to resolve or inspect a specific capability themselves
    (`s3geo.registry().resolve("buffer_analysis").callable`) instead of
    going through a full query() call.

    tolerant:
        When True (the default), a plugin whose import fails (e.g. a
        missing optional dependency such as rasterio or weasyprint) is
        skipped rather than raising - see registry.skipped_plugins.
    """
    return CapabilityRegistry.from_plugin_modules(tolerant=tolerant)


def _to_geojson_dict(layer: Any) -> Any:
    """
    Accept either a GeoJSON FeatureCollection dict or a
    geopandas.GeoDataFrame for a layer value.
    """
    if hasattr(layer, "to_json"):
        return json.loads(layer.to_json(default=str))
    return layer


def query(
    raw_query: str,
    *,
    layers: dict[str, Any],
    context: dict[str, Any] | None = None,
    system_hints: str | None = None,
    tolerant: bool = True,
    strict_params: bool = True,
    max_repair_attempts: int = 1,
    sample_values: bool = False,
) -> S3GeoResult:
    """
    Run a single natural-language spatial query end-to-end.

    Args:
        raw_query:
            The natural-language question.
        layers:
            Named input layers. Each value is either a GeoJSON
            FeatureCollection dict or a geopandas.GeoDataFrame (detected
            via hasattr(layer, "to_json") and converted with
            layer.to_json(default=str)).
        context:
            Optional context forwarded to LLMQuerySpecGenerator.generate,
            e.g. a semantic_planning_context for PostGIS-backed queries.
        system_hints:
            Optional system hints forwarded to
            LLMQuerySpecGenerator.generate.
        tolerant:
            Forwarded to CapabilityRegistry.from_plugin_modules() (same
            meaning as registry()'s tolerant argument). Defaults to True
            so a plugin with a missing optional dependency (e.g.
            ndvi_analysis without rasterio installed) is skipped rather
            than crashing every query() call, even ones that never touch
            that plugin - matching OrchestratorService's own registry
            build. Pass False to opt back into strict, fail-fast import
            behavior.
        strict_params:
            Forwarded to PlannerConfig. Defaults to True so a params key
            the LLM's plan uses that isn't in OP_CATALOG's param_map for
            that operation (e.g. a typo'd or hallucinated parameter name)
            is rejected with a clear PlanningError at planning time,
            instead of being passed straight through to the plugin
            function and failing later with a raw, misleading
            TypeError - matching every PlannerConfig this codebase's own
            test suite constructs. Pass False to opt back into permissive
            pass-through of unrecognized params.

    CRS: before planning, query() measures the combined WGS84 extent of
    ``layers`` and derives a projected CRS suitable for metric work on
    that data (the UTM zone of its centroid, when one zone is accurate
    across the whole extent - see orchestrator.planning.input_data_extent).
    Both are stated to the planner as facts about this query's data, so
    the plan's crs_transform steps don't depend on how the question is
    worded. system_hints are rendered after them and can override them.

    Layers: the planner is also told every layer's name and kind - for a
    raster its band count (and band names from metadata "band_names"),
    size, pixel size, CRS and nodata; for a vector layer its feature count,
    geometry types and attribute fields (see
    orchestrator.planning.input_layers). A plan that reads a layer name
    that isn't in ``layers`` is rejected at generation time and repaired,
    instead of failing later in execution.

        sample_values:
            If True, the planner is also shown the real values of every
            low-cardinality text column (up to ~20 distinct values), so a
            filter condition uses what the data holds (e.g. "اجاره") rather
            than a guess (e.g. "rent") that matches nothing. Off by default:
            it sends sample attribute values to the LLM provider.

        max_repair_attempts:
            How many times the LLM may be re-prompted after its plan fails
            generation-time validation, with the rejected plan and the
            validator's message (default 1; 0 disables repair). Every
            attempt is recorded in S3GeoResult.generation_attempts - repair
            is never silent. HTTP/auth errors and responses with no
            parseable JSON are not repaired.

    Returns:
        S3GeoResult with the identified goal, the operations the plan
        executed (in order), the final output, and the extent/CRS facts
        given to the planner (input_data_extent).

    Raises:
        LLMSpecGenerationError:
            If the LLM's plan still fails generation-time validation after
            max_repair_attempts repairs. .plan is the last rejected plan's
            JSON and .attempts every attempt, oldest first.
        PlanningError:
            If the generated QuerySpec cannot be turned into an
            executable DAG plan.
        S3GeoExecutionError:
            (a RuntimeError) If the DAG plan builds but fails during
            execution - the executor's own error message is included, not a
            generic one, and .query_spec/.plan/.generation_attempts carry
            the plan that failed.
    """
    initial_inputs = {name: _to_geojson_dict(layer) for name, layer in layers.items()}
    # From the original layers, not initial_inputs: a GeoDataFrame's .crs
    # doesn't survive to_json().
    input_data_extent = derive_input_data_extent(layers)
    input_layers = describe_input_layers(layers, sample_values=sample_values)

    client = OpenAICompatibleLLMClient()
    generator = LLMQuerySpecGenerator(client, max_repair_attempts=max_repair_attempts)
    query_spec = generator.generate(
        raw_query,
        context=context or {},
        system_hints=system_hints or "",
        input_data_extent=input_data_extent,
        input_layers=input_layers,
    )

    plan = DeterministicPlanner(PlannerConfig(strict_params=strict_params)).build(query_spec)

    reg = registry(tolerant=tolerant)
    executor = DagExecutor(RegistryCapabilityResolver(reg))
    dag_result = executor.execute(plan, initial_inputs=initial_inputs)

    spec_dict = query_spec_to_dict(query_spec)

    if not dag_result.success:
        raise S3GeoExecutionError(
            str(dag_result.error),
            query_spec=spec_dict,
            plan=generator.last_plan,
            generation_attempts=generator.last_attempts,
        )

    return S3GeoResult(
        goal=query_spec.goal,
        operations=[operation.op for operation in query_spec.operations],
        output=dag_result.outputs[query_spec.operations[-1].output],
        input_data_extent=input_data_extent,
        query_spec=spec_dict,
        plan=generator.last_plan,
        generation_attempts=generator.last_attempts,
    )


def scientific_analysis(input_paths, query, output_dir, *, allowed_root, provenance=None, provider=None, pdf=True):
    """Traceable fixed-method analysis through the standard registry/DAG pipeline."""
    from smart_spatial_system.application.services.scientific_workflow import (
        run_scientific_analysis,
    )
    return run_scientific_analysis(input_paths, query, output_dir, allowed_root=allowed_root,
                                   provenance=provenance, provider=provider, pdf=pdf)

__all__.append("scientific_analysis")
