"""Scientific gates for the existing QuerySpec/DAG/plugin pipeline."""
from typing import Any

from geochat_sdk.decorators import capability
from geochat_sdk.plugin import auto_collect

from plugins._shared.raster_common import make_raster_out, read_raster
from smart_spatial_system.application.services.scientific_remote_sensing import (
    RasterProvenance,
    Requirement,
    ScientificRemoteSensingService,
)


@capability(name='assess_scientific_requirements', description='Preserve requirements and assess documented scientific feasibility; never download data.', required_inputs=['requirements', 'provenance'], optional_inputs=[], output_kind='json', permissions=[])
def assess_scientific_requirements(requirements: list[dict[str, Any]], provenance: dict[str, Any]) -> dict[str, Any]:
    return ScientificRemoteSensingService().assess(
        [Requirement.model_validate(r) for r in requirements], provenance
    ).model_dump(mode='json')


@capability(name='calculate_scientific_index', description='Fixed versioned NDVI/NDMI with documented per-band calibration and quality; no mineral inference.', required_inputs=['raster', 'method_id', 'provenance'], optional_inputs=[], output_kind='raster', permissions=[])
def calculate_scientific_index(raster: Any, method_id: str, provenance: dict[str, Any]):
    array, metadata, transform = read_raster(raster, max_cells=4_000_000)
    p = RasterProvenance.model_validate(provenance)
    if p.crs != metadata.get('crs'):
        raise ValueError('raster and provenance CRS differ')
    if p.transform is not None and p.transform != transform:
        raise ValueError('raster and provenance grids differ')
    result = ScientificRemoteSensingService().execute(
        method_id, {i + 1: a for i, a in enumerate(array)}, p
    )
    return make_raster_out(result.values, {
        **metadata, 'band_count': 1, 'method_id': result.method_id,
        'method_version': result.method_version, 'statistics': result.statistics,
        'provenance': p.model_dump(mode='json'), 'source_urls': result.source_urls,
        'interpretation': 'spectral_index', 'parameters': {},
    }, nodata=-9999)


PLUGIN = auto_collect(id='scientific_remote_sensing', version='1.0.0', name='Scientific Remote Sensing', description='Traceable feasibility and fixed spectral indices.', author='Smart Spatial System', permissions=[])
