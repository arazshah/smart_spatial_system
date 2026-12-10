"""Scientific capability uses existing MCP handles, policy and execution timeout."""
from dataclasses import replace

import anyio
import pytest

from orchestrator.capability_registry import CapabilityRegistry
from smart_spatial_system.interfaces.mcp.config import McpSettings
from smart_spatial_system.interfaces.mcp.policy import PolicyViolation
from smart_spatial_system.interfaces.mcp.runtime import ToolCallError, ToolRuntime


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    monkeypatch.setenv('SMART_SPATIAL_RUNTIME_DIR', str(tmp_path / 'runtime'))
    registry = CapabilityRegistry.from_plugin_modules(tolerant=False)
    return ToolRuntime(registry, McpSettings(artifacts_dir=str(tmp_path / 'artifacts')))


def inputs(method='ndvi'):
    return {'raster': {'data': [[[3, 5]], [[1, 1]]],
                       'metadata': {'crs': 'EPSG:32639', 'transform': [10, 0, 0, 0, -10, 10]}},
            'method_id': method,
            'provenance': {'radiometry': 'surface_reflectance', 'crs': 'EPSG:32639',
                           'grid_id': 'same-grid', 'sources': ['documented product'],
                           'bands': [{'role': 'nir', 'index': 1, 'scale': 1., 'offset': 0.},
                                     {'role': 'red' if method == 'ndvi' else 'swir1',
                                      'index': 2, 'scale': 1., 'offset': 0.}],
                           'quality': {'status': 'provided', 'cloud_shadow_mask_applied': True,
                                       'source': 'documented pre-applied QA'}}}


def call(runtime, name, args):
    return anyio.run(runtime.call, name, args)


@pytest.mark.parametrize('method', ['ndvi', 'ndmi'])
def test_scientific_fixed_index_returns_reusable_artifact_handle(runtime, method):
    handle = call(runtime, 'calculate_scientific_index', inputs(method))
    assert handle['type'] == 'artifact' and handle['kind'] == 'raster'
    assert 'data' not in handle
    stats = call(runtime, 'calculate_raster_statistics',
                 {'raster': {'artifact_id': handle['artifact_id']}})
    assert stats['summary']['global_min'] == pytest.approx(0.5)
    assert stats['summary']['global_max'] == pytest.approx(2 / 3)


def test_scientific_mcp_rejects_formula_fields_and_unknown_methods(runtime):
    args = inputs()
    args['formula'] = '__import__("os")'
    with pytest.raises(PolicyViolation):
        call(runtime, 'calculate_scientific_index', args)
    args = inputs()
    args['method_id'] = 'arbitrary-code'
    with pytest.raises(ToolCallError):
        call(runtime, 'calculate_scientific_index', args)


def test_scientific_mcp_timeout_uses_existing_runtime(runtime):
    async def stalled(**kwargs):
        await anyio.sleep(5)
    name = 'calculate_scientific_index'
    runtime.specs[name] = replace(runtime.specs[name], handler=stalled)
    runtime.settings = replace(runtime.settings, timeout_seconds=0.01)
    with pytest.raises(ToolCallError, match='exceeded'):
        call(runtime, name, inputs())
