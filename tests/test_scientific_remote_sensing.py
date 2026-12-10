import numpy as np
import pytest
from pydantic import ValidationError

from smart_spatial_system.application.services.scientific_remote_sensing import (
    RasterProvenance,
    Requirement,
    ScientificRemoteSensingService,
)


def metadata():
    return dict(sensor='test', product='surface reflectance', processing_level='L2',
                radiometry='surface_reflectance', crs='EPSG:32639', grid_id='grid',
                bands=[dict(role='red', index=2, scale=0.01, offset=0, nodata=-999),
                       dict(role='nir', index=1, scale=0.02, offset=-0.1, nodata=-999)],
                quality=dict(status='provided', cloud_shadow_mask_applied=True, source='documented QA mask'),
                sources=['https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index'])


def test_mapping_scale_offset_and_mask():
    p = RasterProvenance.model_validate(metadata())
    result = ScientificRemoteSensingService().execute('ndvi', {1: np.array([[30., -999, 30]]), 2: np.array([[20., 20., 20.]])}, p, quality_mask=np.array([[True, True, False]]))
    assert result.values[0, 0] == pytest.approx(3 / 7)
    assert np.isnan(result.values[0, 1:]).all()
    assert result.statistics['valid_pixels'] == 1
    assert result.method_version == '1.0.0'


def test_unknown_metadata_and_mineral_preserve_coverage():
    reqs = [Requirement(id='a', original_text='NDVI', objective='vegetation', operation='ndvi'), Requirement(id='b', original_text='gold', objective='gold grade', operation='mineral_grade')]
    result = ScientificRemoteSensingService().assess(reqs, RasterProvenance())
    assert [r.id for r in result.requirements] == ['a', 'b']
    assert [r.status for r in result.requirements] == ['needs_metadata', 'unsupported_method']
    assert result.data_requirements
    assert all(r.source_urls for r in result.data_requirements)


def test_completion_requires_method_artifact_and_matching_operation():
    with pytest.raises(ValidationError):
        Requirement(id='a', original_text='NDVI', objective='vegetation', operation='ndvi', status='completed')
    with pytest.raises(ValidationError):
        Requirement(id='a', original_text='NDVI', objective='vegetation', operation='ndvi', status='completed', method_id='statistics', method_version='1', artifact_ids=['x'])


def test_unknown_quality_cannot_execute():
    m = metadata()
    m['quality'] = {}
    with pytest.raises(ValueError, match='quality'):
        ScientificRemoteSensingService().execute('ndvi', {1: np.ones((2, 2)), 2: np.ones((2, 2))}, RasterProvenance.model_validate(m))


def test_duplicate_mapping_rejected():
    m = metadata()
    m['bands'][1]['index'] = 2
    with pytest.raises(ValidationError):
        RasterProvenance.model_validate(m)


def test_zero_denominator_and_shape_validation():
    p = RasterProvenance.model_validate(metadata())
    service = ScientificRemoteSensingService()
    with pytest.raises(ValueError, match='insufficient data'):
        service.execute('ndvi', {1: np.array([[5.]]), 2: np.array([[0.]])}, p)
    with pytest.raises(ValueError, match='shape'):
        service.execute('ndvi', {1: np.ones((2, 2)), 2: np.ones((2, 1))}, p)


def test_ndmi_independent_offset_and_valid_mask():
    m = metadata()
    m['bands'][0]['role'] = 'swir1'
    p = RasterProvenance.model_validate(m)
    result = ScientificRemoteSensingService().execute('ndmi', {1: np.array([[30., 30.]]), 2: np.array([[20., 20.]])}, p, valid_mask=np.array([[True, False]]))
    assert result.values[0, 0] == pytest.approx(3 / 7)
    assert np.isnan(result.values[0, 1])


def test_recommendations_have_specific_products_and_limits():
    r = Requirement(id='m', original_text='کانی', objective='mineral', operation='mineral_grade')
    assessment = ScientificRemoteSensingService().assess([r], RasterProvenance())
    recommendation = assessment.data_requirements[0]
    assert recommendation.kind == 'supplemental_data'
    candidates = {c.sensor: c for c in recommendation.candidates}
    assert {'Sentinel-2 MSI', 'Landsat OLI', 'ASTER', 'EMIT', 'High-resolution optical'} <= set(candidates)
    assert '2008' in ' '.join(candidates['ASTER'].remaining_limits)
    assert 'طیفی' in ' '.join(candidates['High-resolution optical'].remaining_limits)
    assert all(c.source_urls and c.reason and c.remaining_limits for c in candidates.values())


def test_all_invalid_is_insufficient_data():
    with pytest.raises(ValueError, match='insufficient data'):
        ScientificRemoteSensingService().execute('ndvi', {1: np.full((1, 1), -999.), 2: np.ones((1, 1))}, RasterProvenance.model_validate(metadata()))


def test_statistics_feasibility_without_reflectance_or_quality():
    p = RasterProvenance(bands=[dict(role='unknown', index=1)], crs='EPSG:32639', grid_id='x', sources=['input manifest'])
    req = Requirement(id='s', original_text='آمار', objective='statistics', operation='statistics')
    assessed = ScientificRemoteSensingService().assess([req], p).requirements[0]
    assert assessed.status == 'executable'
    assert assessed.method_id == 'statistics'
    assert assessed.reasons
    completed = Requirement(**{**assessed.model_dump(), 'status': 'completed', 'artifact_ids': ['stats.json']})
    assert completed.status == 'completed'
    with pytest.raises(ValueError, match='index method'):
        ScientificRemoteSensingService().execute('statistics', {1: np.ones((1, 1))}, p)


def test_incompatible_declared_wavelength_is_blocked():
    m = metadata()
    m['bands'][0]['wavelength_nm'] = 1610
    m['bands'][1]['wavelength_nm'] = 665
    req = Requirement(id='n', original_text='NDVI', objective='vegetation', operation='ndvi')
    result = ScientificRemoteSensingService().assess([req], m).requirements[0]
    assert result.status == 'needs_metadata'
    assert any('wavelength' in r for r in result.reasons)


def test_quality_requires_documented_source():
    m = metadata()
    m['quality']['source'] = None
    with pytest.raises(ValueError, match='quality source'):
        ScientificRemoteSensingService().execute('ndvi', {1: np.ones((1, 1)), 2: np.ones((1, 1))}, m)


def test_real_workflow_index_calibration_masks_and_artifact(tmp_path):
    import rasterio
    from rasterio.transform import from_origin

    from smart_spatial_system.application.services.scientific_workflow import (
        run_scientific_analysis,
    )

    path = tmp_path / 'calibrated.tif'
    transform = from_origin(500000, 4000000, 10, 10)
    with rasterio.open(path, 'w', driver='GTiff', width=3, height=1, count=2,
                       dtype='float32', crs='EPSG:32639', transform=transform,
                       nodata=-999) as dst:
        dst.write(np.array([[[30., -999., 30.]], [[20., 20., 20.]]], dtype='float32'))
        # Third pixel cloud was removed by the documented preprocessing mask.
        dst.write_mask(np.array([[255, 255, 0]], dtype='uint8'))
    m = metadata()
    m.update(width=3, height=1, transform=list(transform)[:6])
    m['quality']['source'] = 'fixture preprocessing QA: third pixel cloud; nodata per band'
    result = run_scientific_analysis([str(path)], 'NDVI', str(tmp_path / 'runs'),
                                    allowed_root=str(tmp_path), provenance={path.name:m}, pdf=False)
    req = result['requirements'][0]
    assert req['status'] == 'completed'
    assert result['trace'][0]['operations'] == ['calculate_scientific_index']
    from pathlib import Path
    output = Path(result['output_dir']) / result['artifacts'][0]['path']
    with rasterio.open(output) as src:
        data = src.read(1, masked=True)
        assert data[0, 0] == pytest.approx(3 / 7)
        assert data.mask[0, 1:].all()
    assert result['report']['findings'][0]['computed_data']['valid_pixels'] == 1
