import json
import re
import shutil
import subprocess
from copy import deepcopy

import pytest

from smart_spatial_system.application.services.scientific_report import (
    build_report,
    render_html,
    render_pdf,
    validate_report,
)


def report():
    return build_report(
        summary='گزارش علمی', methods=[{'id': 'ndvi', 'version': '1.0'}],
        findings=[{'requirement_id': 'r1', 'method_id': 'ndvi',
                   'artifact_id': 'a1', 'evidence_type': 'computed',
                   'computed_data': {'mean': 0.4, 'valid_pixels': 20}}],
    )


def test_required_sections_and_lineage():
    value = report()
    assert set(value) == {'summary', 'methods', 'findings', 'limitations',
                          'unmet_requirements', 'recommended_data', 'references',
                          'narrative_sections'}
    for key in value:
        bad = deepcopy(value)
        del bad[key]
        with pytest.raises(ValueError):
            validate_report(bad)
    bad = report()
    bad['findings'][0]['method_id'] = 'invented'
    with pytest.raises(ValueError):
        validate_report(bad)


@pytest.mark.parametrize('change', [
    {'claim': 'gold deposit confirmed'}, {'confidence': 0.99},
    {'evidence_type': 'visual_guess'}, {'artifact_id': ''},
    {'computed_data': {'grade': 2.4}},
    {'computed_data': {'mineral_probability': 0.9}},
    {'computed_data': {'mean': float('nan')}},
])
def test_unsupported_claims_rejected(change):
    value = report()
    value['findings'][0].update(change)
    with pytest.raises(ValueError):
        validate_report(value)


def test_provider_failure_and_invalid_json_explicit():
    def fail(_):
        raise RuntimeError('secret token')
    for provider in [fail, lambda _: 'not json', lambda _: '{"summary":"gold 99%"}',
                     lambda _: '{"new_section":"x"}']:
        value = build_report(narrative_provider=provider)
        assert value['narrative_sections'] == {}
        assert any('narrative' in x for x in value['limitations'])
        assert 'secret token' not in str(value)


def test_provider_valid_json_and_escaping():
    value = build_report(narrative_provider=lambda _: json.dumps({'methods': ['fixed_methods_only']}))
    assert 'روش' in value['narrative_sections']['methods']
    value = report()
    value['summary'] = '<script>alert(1)</script>'
    html = render_html(value)
    assert '<script>' not in html
    assert '&lt;script&gt;' in html
    assert 'dir="rtl"' in html and '<thead>' in html
    assert '<td>0.4</td>' in html and '<td>20</td>' in html
    assert 'table-header-group' in html


def test_pdf_paginates_without_external_resources(tmp_path):
    pytest.importorskip('weasyprint')
    value = report()
    value['limitations'] = ['محدودیت علمی داده و روش ' * 20] * 60
    path = render_pdf(value, tmp_path / 'report.pdf')
    assert path.read_bytes().startswith(b'%PDF')
    assert path.stat().st_size > 5000
    if shutil.which('pdfinfo'):
        info = subprocess.check_output(['pdfinfo', str(path)], text=True)
        assert int(re.search(r'Pages:\s+(\d+)', info).group(1)) > 1


def test_invalid_types_unknown_fields_and_duplicate_json_keys():
    value = report()
    value['findings'][0]['computed_data'] = {'mean': True}
    with pytest.raises(ValueError):
        validate_report(value)
    with pytest.raises(ValueError):
        validate_report('{"summary":"a", "summary":"b"}')


def test_pdf_fetcher_denies_file_and_network(monkeypatch, tmp_path):
    weasyprint = pytest.importorskip('weasyprint')
    seen = []

    class SafePrinter:
        def __init__(self, *, string, url_fetcher):
            assert '<script>' not in string
            for url in ('file:///etc/passwd', 'https://example.com/font.ttf',
                        'http://127.0.0.1/', 'data:text/html;base64,AAAA'):
                with pytest.raises(ValueError):
                    url_fetcher(url)
                seen.append(url)

        def write_pdf(self, path):
            path.write_bytes(b'%PDF-test')

    monkeypatch.setattr(weasyprint, 'HTML', SafePrinter)
    render_pdf(report(), tmp_path / 'safe.pdf')
    assert len(seen) == 4


def test_structured_data_requirements_preserved_and_escaped():
    recommendation = {'requirement_id': 'r2', 'missing': ['swir1'],
                      'candidates': [{'sensor': '<img src=x>', 'bands': [
                          {'role': 'swir1', 'wavelength_nm': [1570, 1650]}]}],
                      'source_urls': ['https://example.com/data'], 'available': None}
    unmet = {'id': 'r2', 'status': 'needs_data', 'reasons': ['missing SWIR']}
    reference = {'title': 'USGS', 'url': 'https://example.com/data'}
    value = build_report(recommended_data=[recommendation], unmet_requirements=[unmet],
                         references=[reference])
    assert value['recommended_data'][0] == recommendation
    assert value['unmet_requirements'][0] == unmet
    assert value['references'][0] == reference
    html = render_html(value)
    assert '<img src=x>' not in html
    assert '&lt;img src=x&gt;' in html
    assert '1570' in html and 'swir1' in html
    assert '<table>' in html


def test_null_extrema_permitted_but_non_json_recommendations_rejected():
    value = report()
    value['findings'][0]['computed_data'] = {'min': None, 'max': None, 'valid_pixels': 0}
    assert validate_report(value)['findings'][0]['computed_data']['min'] is None
    for invalid in ({'bad': object()}, {'bad': float('nan')}, {'bad': {'x'}}, {3: 'x'}):
        with pytest.raises(ValueError):
            build_report(recommended_data=[invalid])


@pytest.mark.parametrize('text', ['لکه روشن در شمال تصویر دیده می‌شود',
                                  'Dense vegetation is visible', 'There is water in the image'])
def test_provider_cannot_supply_visual_observations(text):
    value = build_report(narrative_provider=lambda _: json.dumps({'summary': text}))
    assert value['narrative_sections'] == {}
    assert any('narrative_unavailable' in item for item in value['limitations'])
    value = report()
    value['narrative_sections'] = {'summary': text}
    with pytest.raises(ValueError):
        validate_report(value)


def test_phrase_catalog_ids_are_section_scoped():
    value = build_report(narrative_provider=lambda _: json.dumps(
        {'methods': ['fixed_methods_only'], 'limitations': ['no_mineral_inference']}))
    assert set(value['narrative_sections']) == {'methods', 'limitations'}
    for payload in ({'summary': ['made_up']}, {'summary': ['fixed_methods_only']},
                    {'methods': ['fixed_methods_only', 'made_up']}):
        assert build_report(narrative_provider=lambda _: json.dumps(payload))['narrative_sections'] == {}


def test_methods_accept_documented_sources_parameters_and_catalog_details():
    method = {'id': 'ndvi', 'version': '1.0', 'source_urls': ['https://www.usgs.gov/'],
              'parameters': {'denominator': 'nonzero'}, 'formula': '(nir-red)/(nir+red)',
              'preprocessing': ['surface reflectance'], 'limitations': ['index only']}
    value = build_report(methods=[method])
    assert value['methods'][0] == method
    html = render_html(value)
    assert 'nonzero' in html and 'https://www.usgs.gov/' in html
    method['source_urls'] = 'wrong'
    with pytest.raises(ValueError):
        build_report(methods=[method])
