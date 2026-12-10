import json

from smart_spatial_system.application.services.scientific_requirements import extract_requirements


def test_fallback_preserves_persian_unknown_and_mineral_requests():
    query = 'NDVI را محاسبه کن؛ عیار طلا و ذخیره معدن را تعیین کن؛ نقشه رازآلود بساز'
    result = extract_requirements(query)
    requirements = result['requirements']
    assert requirements[0]['operation'] == 'ndvi'
    assert all(r['operation'] == 'unsupported' for r in requirements[1:])
    assert any('عیار' in r['original_text'] for r in requirements)
    assert any('ذخیره' in r['original_text'] for r in requirements)
    assert any('رازآلود' in r['original_text'] for r in requirements)
    for span in result['audit']['source_clauses']:
        assert query[span['start']:span['end']] == span['text']
    assert len({r['id'] for r in requirements}) == len(requirements)


def test_compound_clause_preserves_both_indices_and_mineral_evidence():
    result = extract_requirements('Compute NDVI NDMI mineral grade')
    assert {r['operation'] for r in result['requirements']} == {'ndvi', 'ndmi', 'unsupported'}


def test_provider_cannot_substitute_statistics_or_drop_coverage():
    def provider(**kwargs):
        return {'requirements': [{'id': 'r1', 'original_text': 'NDVI', 'objective': 'statistics',
                                  'operation': 'statistics', 'requested_outputs': []}]}
    result = extract_requirements('NDVI; estimate mineral resource; unknown task', provider)
    assert [r['operation'] for r in result['requirements']] == ['ndvi', 'unsupported', 'unsupported']
    assert result['audit']['provider_calls'] <= 2


def test_strict_provider_rejection_and_exception_redaction():
    calls = []
    def provider(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return {'requirements': [], 'code': 'import os'}
        raise RuntimeError('SECRET_TOKEN https://secret.internal')
    result = extract_requirements('calculate NDMI', provider)
    assert len(calls) == 2
    assert result['requirements'][0]['operation'] == 'ndmi'
    assert 'SECRET_TOKEN' not in json.dumps(result)
    assert 'secret.internal' not in json.dumps(result)
    assert result['audit']['events'] == ['invalid_provider_response', 'provider_error']


def test_valid_chat_completion_can_supply_bounded_output_labels():
    payload = {'requirements': [{'id': 'r1', 'original_text': 'NDVI map',
                'objective': 'Vegetation index', 'operation': 'ndvi', 'requested_outputs': ['map']}]}
    def provider(**kwargs):
        return {'choices': [{'message': {'content': json.dumps(payload)}}]}
    result = extract_requirements('NDVI map', provider)
    assert result['requirements'][0]['requested_outputs'] == ['map']
    assert result['audit']['provider_calls'] == 1
    assert result['audit']['provider_accepted'] is True


def test_empty_and_phrase_preservation():
    result = extract_requirements('شاخص پوشش گیاهی را محاسبه کن')
    assert result['requirements'][0]['operation'] == 'ndvi'
    assert result['requirements'][0]['original_text'] == 'شاخص پوشش گیاهی را محاسبه کن'


def test_query_bounds_reject_before_provider():
    import pytest

    def provider(**kwargs):
        pytest.fail('invalid input must not reach provider')

    for query in ('', ' ' * 10, 'x' * 12001, ';'.join(['task'] * 101)):
        with pytest.raises(ValueError):
            extract_requirements(query, provider)
    assert len(extract_requirements('x' * 12000)['requirements']) == 1
    assert len(extract_requirements(';'.join(['task'] * 100))['requirements']) == 100


def test_decimal_is_not_a_clause_boundary():
    result = extract_requirements('NDVI threshold 0.25; unknown')
    assert [s['text'] for s in result['audit']['source_clauses']] == ['NDVI threshold 0.25', 'unknown']


def test_shared_output_requests_apply_to_indices_without_dropping_clauses():
    result = extract_requirements('NDVI و NDMI را در نقشه و PDF ارائه کن')
    indices = [r for r in result['requirements'] if r['operation'] in ('ndvi', 'ndmi')]
    assert len(indices) == 2
    assert all(set(r['requested_outputs']) >= {'map', 'pdf'} for r in indices)
    assert any('PDF' in r['original_text'] for r in result['requirements'])


def test_analytical_residual_cannot_be_hidden_by_recognized_operation():
    for query, operation in [('آمار را محاسبه کن همراه با تشخیص آب', 'statistics'),
                             ('NDVI above0.3', 'ndvi'),
                             ('NDVI identify alteration', 'ndvi'),
                             ('NDMI کمتر از صفر', 'ndmi')]:
        requirements = extract_requirements(query)['requirements']
        assert {r['operation'] for r in requirements} >= {operation, 'unsupported'}
        assert any(r['operation'] == 'unsupported' and r['original_text'] == query
                   for r in requirements)


def test_histogram_is_explicit_statistics_without_residual():
    result = extract_requirements('histogram')
    assert [r['operation'] for r in result['requirements']] == ['statistics']
