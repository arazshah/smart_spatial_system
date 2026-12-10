"""Exercise the local scientific workflow at real raster and filesystem boundaries."""
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from smart_spatial_system.application.services.scientific_report import validate_report
from smart_spatial_system.application.services.scientific_workflow import run_scientific_analysis


@pytest.fixture
def tiny_raster(tmp_path):
    path = tmp_path / 'allowed' / 'tiny.tif'
    path.parent.mkdir()
    with rasterio.open(path, 'w', driver='GTiff', width=2, height=2, count=1,
                       dtype='float32', crs='EPSG:32639',
                       transform=from_origin(500000, 4000000, 10, 10), nodata=-9999) as dst:
        dst.write(np.array([[1, 2], [3, -9999]], dtype='float32'), 1)
    return path


def test_workflow_rejects_input_symlink_outside_allowed_root(tiny_raster, tmp_path):
    outside = tmp_path / 'outside.tif'
    outside.write_bytes(tiny_raster.read_bytes())
    linked = tiny_raster.parent / 'linked.tif'
    linked.symlink_to(outside)
    with pytest.raises((ValueError, PermissionError)):
        run_scientific_analysis([str(linked)], 'statistics', str(tmp_path / 'out'),
                                allowed_root=str(tiny_raster.parent), pdf=False)
    assert not (tmp_path / 'out').exists()


def test_workflow_unknown_metadata_blocks_ndvi_but_completes_stored_statistics(tiny_raster):
    result = run_scientific_analysis([str(tiny_raster)], 'NDVI; statistics; mineral grade',
                                    str(tiny_raster.parent / 'out'),
                                    allowed_root=str(tiny_raster.parent), pdf=False)
    requirements = result['requirements']
    by_operation = {r['operation']: r for r in requirements}
    assert by_operation['ndvi']['status'] in {'needs_metadata', 'needs_data'}
    assert by_operation['statistics']['status'] == 'completed'
    assert by_operation['statistics']['artifact_ids']
    assert by_operation['unsupported']['status'] == 'unsupported_method'
    assert not by_operation['ndvi']['artifact_ids']
    report = validate_report(result['report'])
    assert report['findings']
    stats_id = by_operation['statistics']['id']
    assert all(f['requirement_id'] == stats_id for f in report['findings'])
    assert report['unmet_requirements']


def test_workflow_rejects_unauthorized_output_before_provider(tiny_raster, tmp_path):
    def forbidden_provider(**kwargs):
        pytest.fail('unauthorized output must fail before provider')
    outside = tmp_path / 'outside-output'
    with pytest.raises((ValueError, PermissionError)):
        run_scientific_analysis([str(tiny_raster)], 'statistics', str(outside),
                                allowed_root=str(tiny_raster.parent), provider=forbidden_provider,
                                pdf=False)
    assert not outside.exists()


def test_workflow_rejects_disagreeing_crs_before_execution(tiny_raster, monkeypatch):
    def forbidden_execution(*args, **kwargs):
        pytest.fail('metadata disagreement must fail before DAG execution')
    monkeypatch.setattr('smart_spatial_system.application.services.scientific_workflow.DagExecutor.execute',
                        forbidden_execution)
    with pytest.raises(ValueError, match='disagrees'):
        run_scientific_analysis([str(tiny_raster)], 'statistics',
                                str(tiny_raster.parent / 'out'),
                                allowed_root=str(tiny_raster.parent), pdf=False,
                                provenance={str(tiny_raster): {'crs': 'EPSG:4326'}})


def test_workflow_rejects_ambiguous_basename_provenance(tiny_raster):
    other = tiny_raster.parent / 'second' / tiny_raster.name
    other.parent.mkdir()
    other.write_bytes(tiny_raster.read_bytes())
    with pytest.raises(ValueError, match='ambiguous'):
        run_scientific_analysis([str(tiny_raster), str(other)], 'statistics',
                                str(tiny_raster.parent / 'out'),
                                allowed_root=str(tiny_raster.parent), pdf=False,
                                provenance={tiny_raster.name: {'crs': 'EPSG:32639'}})


def test_workflow_same_basenames_keep_canonical_metadata_separate(tiny_raster):
    other = tiny_raster.parent / 'second' / tiny_raster.name
    other.parent.mkdir()
    other.write_bytes(tiny_raster.read_bytes())
    result = run_scientific_analysis([str(tiny_raster), str(other)], 'statistics',
                                    str(tiny_raster.parent / 'out'),
                                    allowed_root=str(tiny_raster.parent), pdf=False,
                                    provenance={str(tiny_raster): {'crs': 'EPSG:32639',
                                                'sensor': 'first'},
                                                str(other): {'crs': 'EPSG:32639', 'sensor': 'second'}})
    assert [m['provenance']['sensor'] for m in result['manifests']] == ['first', 'second']
    assert len({r['id'] for r in result['requirements']}) == 2


def test_workflow_disguised_vrt_cannot_read_outside_root(tiny_raster, tmp_path):
    outside = tmp_path / 'outside.tif'
    outside.write_bytes(tiny_raster.read_bytes())
    disguised = tiny_raster.parent / 'disguised.tif'
    disguised.write_text(f'''<VRTDataset rasterXSize="2" rasterYSize="2">
      <SRS>EPSG:32639</SRS><GeoTransform>500000,10,0,4000000,0,-10</GeoTransform>
      <VRTRasterBand dataType="Float32" band="1"><SimpleSource>
        <SourceFilename relativeToVRT="0">{outside}</SourceFilename><SourceBand>1</SourceBand>
        <SrcRect xOff="0" yOff="0" xSize="2" ySize="2"/>
        <DstRect xOff="0" yOff="0" xSize="2" ySize="2"/>
      </SimpleSource></VRTRasterBand></VRTDataset>''')
    with pytest.raises((ValueError, rasterio.errors.RasterioIOError)):
        run_scientific_analysis([str(disguised)], 'statistics',
                                str(tiny_raster.parent / 'out'),
                                allowed_root=str(tiny_raster.parent), pdf=False)


def test_workflow_rejects_disagreeing_shape_before_execution(tiny_raster, monkeypatch):
    def forbidden_execution(*args, **kwargs):
        pytest.fail('metadata shape disagreement must fail before DAG execution')
    monkeypatch.setattr('smart_spatial_system.application.services.scientific_workflow.DagExecutor.execute',
                        forbidden_execution)
    metadata = {'crs': 'EPSG:32639', 'width': 999, 'height': 2, 'grid_id': 'grid',
                'sources': ['documented'], 'bands': [{'role': 'unknown', 'index': 1}]}
    with pytest.raises(ValueError, match='disagrees'):
        run_scientific_analysis([str(tiny_raster)], 'statistics',
                                str(tiny_raster.parent / 'out'),
                                allowed_root=str(tiny_raster.parent), pdf=False,
                                provenance={str(tiny_raster): metadata})


def test_workflow_csv_escapes_spreadsheet_formula_but_preserves_source_json(tiny_raster):
    import csv
    from pathlib import Path

    query = '=1+1'
    result = run_scientific_analysis([str(tiny_raster)], query,
                                    str(tiny_raster.parent / 'out'),
                                    allowed_root=str(tiny_raster.parent), pdf=False)
    assert result['requirements'][0]['original_text'].startswith('=')
    with (Path(result['output_dir']) / 'requirements.csv').open(encoding='utf-8-sig') as stream:
        row = next(csv.DictReader(stream))
    assert row['original_text'].startswith("'=")


def test_workflow_histogram_request_contains_actual_histogram(tiny_raster):
    import json
    from pathlib import Path

    result = run_scientific_analysis([str(tiny_raster)], 'histogram',
                                    str(tiny_raster.parent / 'histogram-out'),
                                    allowed_root=str(tiny_raster.parent), pdf=False)
    requirement = result['requirements'][0]
    assert requirement['status'] == 'completed'
    artifact = next(a for a in result['artifacts'] if a['id'] in requirement['artifact_ids'])
    payload = json.loads((Path(result['output_dir']) / artifact['path']).read_text())

    def find_histograms(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == 'histogram' and child:
                    yield child
                yield from find_histograms(child)
        elif isinstance(value, list):
            for child in value:
                yield from find_histograms(child)

    histograms = list(find_histograms(payload))
    assert histograms, 'completed histogram requires computed histogram artifact'
    assert all(isinstance(histogram, list) for histogram in histograms)
    assert sum(row['count'] for row in histograms[0]) == 3


def test_workflow_nan_nodata_still_produces_strict_json(tiny_raster):
    import json
    from pathlib import Path

    with rasterio.open(tiny_raster, 'r+') as dst:
        dst.nodata = np.nan
        dst.write(np.array([[1, 2], [3, np.nan]], dtype='float32'), 1)
    result = run_scientific_analysis([str(tiny_raster)], 'statistics',
                                    str(tiny_raster.parent / 'nan-out'),
                                    allowed_root=str(tiny_raster.parent), pdf=False)
    assert result['requirements'][0]['status'] == 'completed'
    json.dumps(result, allow_nan=False)
    stored = json.loads((Path(result['output_dir']) / 'result.json').read_text())
    assert stored['report']['findings'][0]['computed_data']['valid_pixels'] == 3
