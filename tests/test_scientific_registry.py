import pytest

from orchestrator.capability_registry import CapabilityRegistry
from orchestrator.planning.op_catalog import OP_CATALOG
from smart_spatial_system.interfaces.mcp.catalog import build_tool_specs


def test_scientific_capabilities_registered_and_catalogued():
    registry = CapabilityRegistry.from_plugin_modules(tolerant=False)
    specs = build_tool_specs(registry)
    for name in ('assess_scientific_requirements', 'calculate_scientific_index'):
        assert callable(registry.resolve(name).callable)
        assert name in specs
        assert name in OP_CATALOG
    assert specs['calculate_scientific_index'].output_kind == 'raster'
    assert 'expression' not in specs['calculate_scientific_index'].params


def test_scientific_index_rejects_unbounded_input():
    from plugins.scientific_remote_sensing import calculate_scientific_index
    with pytest.raises(ValueError):
        calculate_scientific_index({'data': [], 'metadata': {}}, 'arbitrary-code', {})
