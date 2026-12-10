"""Validated scientific evidence reports; model output is limited to qualitative notes.

Only trusted application computations may supply findings. This schema is not an
attestation that a caller actually performed a computation: execution lineage must
be checked by the orchestrator before supplying its artifact identifiers.
"""
from __future__ import annotations

import base64
import json
import math
from copy import deepcopy
from html import escape
from pathlib import Path
from typing import Any, Callable

SECTIONS = ('summary', 'methods', 'findings', 'limitations', 'unmet_requirements',
            'recommended_data', 'references', 'narrative_sections')
# Deliberately closed vocabulary: arbitrary mineral/grade/confidence fields cannot
# be smuggled into evidence tables under an innocuous top-level finding.
METRICS = {'min', 'max', 'mean', 'median', 'std', 'count', 'valid_pixels',
           'invalid_pixels', 'nodata_pixels', 'total_pixels', 'valid_fraction',
           'masked_pixels', 'pixel_count'}
LABELS = {'summary': 'خلاصه', 'methods': 'روش‌ها', 'findings': 'یافته‌ها',
          'limitations': 'محدودیت‌ها', 'unmet_requirements': 'نیازهای برآورده‌نشده',
          'recommended_data': 'داده‌های پیشنهادی', 'references': 'منابع',
          'narrative_sections': 'توضیحات تکمیلی'}


# Provider chooses IDs, never writes observations. These phrases are independent
# of image content and cannot assert that an execution or calibration occurred.
NARRATIVE_CATALOG = {
    'summary': {'evidence_tables': 'تفسیر علمی باید بر داده‌های محاسبه‌شده و شواهد قابل ردیابی تکیه کند.'},
    'methods': {'fixed_methods_only': 'روش‌های ثابت و مستند باید همراه با پیش‌شرط‌های علمی آن‌ها بررسی شوند.'},
    'limitations': {
        'no_mineral_inference': 'شاخص طیفی به‌تنهایی اثبات نوع کانی، عیار یا ذخیره نیست.',
        'metadata_required': 'تفسیر به شناسنامه معتبر داده، کیفیت و هم‌ترازی شبکه وابسته است.',
        'resampling_limits': 'بازنمونه‌گیری اطلاعات طیفی یا مکانی جدید ایجاد نمی‌کند.',
    },
}
METHOD_OPTIONAL = {'source_urls', 'parameters', 'formula', 'band_roles', 'objective',
                   'preprocessing', 'compatible_sensors', 'validity_range', 'validity_notes', 'limitations'}


def _provider_notes(raw):
    selection = _decode(raw)
    if not isinstance(selection, dict) or not set(selection) <= set(NARRATIVE_CATALOG):
        _fail('provider must select catalog sections')
    result = {}
    for section, ids in selection.items():
        if (not isinstance(ids, list) or not ids or len(ids) > 10 or
                any(not isinstance(key, str) or key not in NARRATIVE_CATALOG[section] for key in ids)):
            _fail('provider must select section-scoped catalog phrase IDs')
        result[section] = '\n'.join(NARRATIVE_CATALOG[section][key] for key in dict.fromkeys(ids))
    return result


def _fail(message: str) -> None:
    raise ValueError('Invalid scientific report: ' + message)


def _text(value: Any, *, empty: bool = False) -> bool:
    return isinstance(value, str) and (empty or bool(value.strip())) and len(value) <= 20000


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail('duplicate JSON key')
        result[key] = value
    return result


def _decode(payload):
    if isinstance(payload, str):
        if len(payload) > 2_000_000:
            _fail('JSON exceeds size limit')
        try:
            return json.loads(payload, object_pairs_hook=_pairs,
                              parse_constant=lambda _: _fail('nonfinite JSON value'))
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ValueError('Invalid scientific report: malformed JSON') from exc
    return payload


def _validate_json_tree(value, depth=0):
    """Keep trusted metadata structured while bounding recursive rendering work."""
    if depth > 12:
        _fail('structured metadata exceeds depth limit')
    if value is None or type(value) is bool:
        return
    if type(value) in (int, float):
        if not math.isfinite(value):
            _fail('structured metadata requires finite numbers')
        return
    if isinstance(value, str):
        if not _text(value, empty=True):
            _fail('structured metadata text exceeds size limit')
        return
    if isinstance(value, (dict, list)):
        if len(value) > 1000:
            _fail('structured metadata exceeds item limit')
        if isinstance(value, dict):
            if any(not _text(key) for key in value):
                _fail('structured metadata requires string keys')
            children = value.values()
        else:
            children = value
        for child in children:
            _validate_json_tree(child, depth + 1)
        return
    _fail('structured metadata must contain JSON values only')


def _render_metadata(value):
    """Escape every scalar; structured metadata is never interpreted as markup."""
    if isinstance(value, dict):
        # Definition lists can flow across pages even for long candidate lists;
        # nesting everything inside a single table row would prevent pagination.
        return ('<dl>' + ''.join('<dt>' + escape(key) + '</dt><dd>' +
                _render_metadata(item) + '</dd>' for key, item in value.items()) + '</dl>')
    if isinstance(value, list):
        return ''.join('<div>' + _render_metadata(item) + '</div>' for item in value)
    return escape(str(value) if value is not None else 'نامعلوم', quote=True)


def validate_report(payload: dict | str) -> dict:
    """Return a defensive copy, rejecting missing/unknown keys and unsafe claims."""
    report = _decode(payload)
    if not isinstance(report, dict) or set(report) != set(SECTIONS):
        _fail('all and only required sections must be present')
    if not _text(report['summary'], empty=True):
        _fail('summary must be text')
    for name in SECTIONS[1:-1]:
        if not isinstance(report[name], list) or len(report[name]) > 10000:
            _fail(name + ' must be a bounded list')
    if any(not _text(item) for item in report['limitations']):
        _fail('limitations entries must be text')
    for name in ('unmet_requirements', 'recommended_data', 'references'):
        for item in report[name]:
            if isinstance(item, str):
                if not _text(item):
                    _fail(name + ' entries must be nonempty text')
            elif isinstance(item, dict) and item:
                _validate_json_tree(item)
            else:
                _fail(name + ' entries must be text or nonempty structured objects')
    method_ids = set()
    for method in report['methods']:
        if (not isinstance(method, dict) or not {'id', 'version'} <= set(method)
                or not set(method) <= {'id', 'version'} | METHOD_OPTIONAL
                or not _text(method['id']) or not _text(method['version'])
                or method['id'] in method_ids):
            _fail('methods require unique id and version and documented fields only')
        _validate_json_tree(method)
        for name in ('source_urls', 'band_roles', 'preprocessing', 'compatible_sensors', 'limitations'):
            if name in method and (not isinstance(method[name], list) or any(not _text(item) for item in method[name])):
                _fail('method ' + name + ' must be a list of text')
        if 'parameters' in method and not isinstance(method['parameters'], dict):
            _fail('method parameters must be structured JSON')
        method_ids.add(method['id'])
    keys = {'requirement_id', 'method_id', 'artifact_id', 'evidence_type', 'computed_data'}
    for finding in report['findings']:
        if not isinstance(finding, dict) or set(finding) != keys:
            _fail('finding requires lineage and computed evidence only')
        if any(not _text(finding[k]) for k in keys - {'computed_data'}):
            _fail('finding lineage must be nonempty text')
        if finding['method_id'] not in method_ids or finding['evidence_type'] != 'computed':
            _fail('finding must reference a versioned method and computed evidence')
        metrics = finding['computed_data']
        if not isinstance(metrics, dict) or not metrics or not set(metrics) <= METRICS:
            _fail('unsupported computed metrics')
        for name, value in metrics.items():
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
                _fail('metrics must be finite numbers or null')
            if value is not None and (name.endswith('pixels') or name in {'count', 'pixel_count'}):
                if value < 0 or int(value) != value:
                    _fail('pixel counts must be nonnegative integers')
    narrative = report['narrative_sections']
    if not isinstance(narrative, dict) or not set(narrative) <= {'summary', 'methods', 'limitations'}:
        _fail('unsupported narrative section')
    for section, value in narrative.items():
        if not _text(value) or any(phrase not in NARRATIVE_CATALOG[section].values()
                                   for phrase in value.split('\n')):
            _fail('narrative must contain trusted catalog phrases only')
    return deepcopy(report)


def build_report(*, summary='', methods=None, findings=None, limitations=None,
                 unmet_requirements=None, recommended_data=None, references=None,
                 narrative_provider: Callable[[dict], str] | None = None) -> dict:
    """Build from trusted execution data; optional provider sees a defensive copy.

    The provider returns JSON such as {"methods": ["fixed_methods_only"],
    "limitations": ["no_mineral_inference"]}; IDs come from NARRATIVE_CATALOG.
    Free text is rejected, including qualitative visual observations.
    Provider errors are represented explicitly without exposing provider messages
    (which can contain credentials). Provider cannot modify evidence or sections.
    """
    report = dict(summary=summary, methods=methods or [], findings=findings or [],
                  limitations=limitations or [], unmet_requirements=unmet_requirements or [],
                  recommended_data=recommended_data or [], references=references or [],
                  narrative_sections={})
    report = validate_report(report)
    if narrative_provider is not None:
        try:
            raw = narrative_provider(deepcopy(report))
            if not isinstance(raw, str):
                _fail('provider must return JSON text')
            candidate = deepcopy(report)
            candidate['narrative_sections'] = _provider_notes(raw)
            report = validate_report(candidate)
        except Exception:
            report['limitations'].append('narrative_unavailable: provider failed or returned invalid qualitative JSON')
    return report


def _font_css() -> str:
    # Fixed local allowlist only; neither report nor provider selects a resource.
    paths = ('/usr/share/fonts/truetype/vazirmatn/Vazirmatn-Regular.ttf',
             '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    for name in paths:
        font = Path(name)
        if font.is_file():
            encoded = base64.b64encode(font.read_bytes()).decode('ascii')
            return "@font-face {font-family: Persian;src:url(data:font/ttf;base64," + encoded + ");}"
    return ''


def render_html(report: dict | str) -> str:
    """Render escaped values only, with real computed metric tables and RTL print CSS."""
    report = validate_report(report)
    def e(value):
        return escape(str(value), quote=True)
    parts = ['<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">',
             '<title>گزارش علمی سنجش‌ازدور</title><style>', _font_css(),
             '''@page {size:A4; margin:18mm; @bottom-center {content:counter(page);}}
             body {font-family:Persian,sans-serif;direction:rtl;font-size:11pt;line-height:1.8;overflow-wrap:anywhere;}
             dt {font-weight:bold;break-after:avoid;} dd {margin:0 12px 8px 0;} h1 {font-size:20pt;} h2 {font-size:15pt;break-after:avoid;}
             table {border-collapse:collapse;width:100%;margin:12px 0;table-layout:fixed;}
             th,td {border:1px solid #aaa;padding:5px;text-align:right;overflow-wrap:anywhere;}
             thead {display:table-header-group;} tr {break-inside:avoid;} p {orphans:3;widows:3;}
             </style><body><h1>گزارش علمی سنجش‌ازدور</h1>''']
    for section in SECTIONS:
        parts.append('<h2>' + LABELS[section] + '</h2>')
        value = report[section]
        if section == 'summary':
            parts.append('<p>' + e(value) + '</p>')
        elif section == 'methods':
            parts.append('<table><thead><tr><th>روش</th><th>نسخه</th></tr></thead><tbody>')
            parts.extend('<tr><td>' + e(m['id']) + '</td><td>' + e(m['version']) + '</td></tr>' for m in value)
            parts.append('</tbody></table>')
            for method in value:
                details = {key: item for key, item in method.items() if key not in {'id', 'version'}}
                if details:
                    parts.append('<h3>' + e(method['id']) + '</h3>' + _render_metadata(details))
        elif section == 'findings':
            for f in value:
                parts.append('<p>' + e(' / '.join(f[k] for k in ('requirement_id', 'method_id', 'artifact_id', 'evidence_type'))) + '</p>')
                parts.append('<table><thead><tr><th>شاخص محاسبه‌شده</th><th>مقدار</th></tr></thead><tbody>')
                parts.extend('<tr><td>' + e(k) + '</td><td>' + e(v if v is not None else 'نامعلوم') + '</td></tr>' for k, v in f['computed_data'].items())
                parts.append('</tbody></table>')
        elif section == 'narrative_sections':
            parts.extend('<h3>' + LABELS[k] + '</h3><p>' + e(v) + '</p>' for k, v in value.items())
        else:
            parts.extend('<div>' + _render_metadata(item) + '</div>' for item in value)
    return ''.join(parts) + '</body></html>'


def render_pdf(report: dict | str, output_path: str | Path) -> Path:
    """Print generated HTML. Deny every URL except the generated font data URI.

    Requires the project's optional ``pdf`` extra and a Persian-capable font on
    the host. No model HTML, user CSS, image resources, or clickable links enter
    the renderer. Output path must be authorized by the calling artifact service.
    """
    from weasyprint import HTML
    html = render_html(report)
    font_data = _font_css()
    if not font_data:
        raise RuntimeError('A Persian-capable local font is required for PDF output')
    allowed_url = font_data.split('url(', 1)[1].split(');', 1)[0]

    def fetch(url, *args, **kwargs):
        if url != allowed_url:
            raise ValueError('External PDF resources are disabled')
        data = base64.b64decode(url.split(',', 1)[1])
        try:
            from weasyprint.urls import URLFetcherResponse
        except ImportError:  # WeasyPrint versions before the response API.
            return {'string': data, 'mime_type': 'font/ttf'}
        return URLFetcherResponse(url, body=data, headers={'Content-Type': 'font/ttf'})

    fetch._fail_on_errors = True
    path = Path(output_path)
    HTML(string=html, url_fetcher=fetch).write_pdf(path)
    return path
