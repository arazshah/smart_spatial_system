"""Scientific use case: validate evidence, then delegate computation to the existing DAG.

Input files are read only. Each run gets a new directory; prior runs are never reused.
Metadata supplied by the caller is an attestation, not automatic sensor detection.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import uuid
from pathlib import Path

import numpy as np
import rasterio

from orchestrator.capability_registry import CapabilityRegistry
from orchestrator.planning.capability_resolver import RegistryCapabilityResolver
from orchestrator.planning.dag_executor import DagExecutor
from orchestrator.planning.planner import DeterministicPlanner, PlannerConfig
from orchestrator.planning.spec import EntitySpec, OperationSpec, QuerySpec
from smart_spatial_system.application.services.scientific_remote_sensing import (
    METHODS,
    BandProvenance,
    RasterProvenance,
    Requirement,
    ScientificRemoteSensingService,
)
from smart_spatial_system.application.services.scientific_report import (
    build_report,
    render_html,
    render_pdf,
)
from smart_spatial_system.application.services.scientific_requirements import extract_requirements


def _save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')


def run_scientific_analysis(input_paths: list[str], query: str, output_dir: str, *,
                            allowed_root: str, provenance: dict[str, dict] | None = None,
                            provider=None, pdf: bool = True) -> dict:
    root = Path(allowed_root).resolve(strict=True)
    if not root.is_dir() or not input_paths or len(input_paths) > 8:
        raise ValueError('one to eight local raster files required')
    sources = []
    for value in input_paths:
        path = Path(value)
        path = (path if path.is_absolute() else root / path).resolve(strict=True)
        if not path.is_relative_to(root) or path.suffix.lower() not in {'.tif', '.tiff'} or not path.is_file():
            raise ValueError('input outside allowed root or invalid raster')
        if path.stat().st_size > 512 * 1024 * 1024:
            raise ValueError('input exceeds file budget')
        with path.open('rb') as stream:
            if stream.read(4) not in {b'II\x2a\x00', b'MM\x00\x2a', b'II\x2b\x00', b'MM\x00\x2b'}:
                raise ValueError('only genuine GeoTIFF input supported')
        sources.append(path)
    for basename in {p.name for p in sources}:
        if sum(p.name == basename for p in sources) > 1 and basename in (provenance or {}):
            raise ValueError('ambiguous basename provenance; use canonical paths')
    destination = Path(output_dir)
    destination = (destination if destination.is_absolute() else root / destination).resolve()
    if not destination.is_relative_to(root) or any(destination == s for s in sources):
        raise ValueError('output outside allowed root or overlaps input')
    extracted = extract_requirements(query, provider=provider)
    run_id = str(uuid.uuid4())
    folder = destination / run_id
    folder.mkdir(parents=True, exist_ok=False)
    _save(folder / 'status.json', {'run_id': run_id, 'status': 'running'})
    requirements, recommendations, findings, artifacts, manifests, traces = [], [], [], [], [], []
    limitations = ['شناسنامهٔ ارائه‌شده توسط فراخواننده باید با فرادادهٔ اصلی تطبیق داده شود.',
                   'آمار مقادیر ذخیره‌شده نشان‌دهندهٔ بازتابندگی تأییدشده یا تشخیص کانی نیست.',
                   'هیچ تصویر به مدل زبانی ارسال نشده است؛ تشخیص عیار، ذخیره و احتمال کانه‌زایی پشتیبانی نمی‌شود.']
    try:
        registry = CapabilityRegistry.from_plugin_modules(tolerant=False)
        executor = DagExecutor(RegistryCapabilityResolver(registry))
        for file_no, path in enumerate(sources, 1):
            with rasterio.Env(GDAL_PAM_ENABLED='NO', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'), rasterio.open(path, driver='GTiff') as src:
                if not src.crs or src.width * src.height * src.count > 4_000_000:
                    raise ValueError('missing CRS or raster exceeds cell budget')
                if any(dtype.startswith('complex') for dtype in src.dtypes):
                    raise ValueError('complex raster unsupported')
                raw = src.read().astype('float64')
                masks = src.read_masks() > 0
                raw[~masks] = np.nan
                supplied = (provenance or {}).get(str(path), (provenance or {}).get(path.name))
                if supplied is not None:
                    p = RasterProvenance.model_validate(supplied)
                    if (p.width is not None and p.width != src.width) or (p.height is not None and p.height != src.height):
                        raise ValueError('provenance shape disagrees with raster dimensions')
                    if p.crs != str(src.crs) or (p.transform is not None and p.transform != list(src.transform)[:6]):
                        raise ValueError('supplied provenance disagrees with raster grid')
                else:
                    p = RasterProvenance(crs=str(src.crs), grid_id=f'input-{file_no}',
                        width=src.width, height=src.height, transform=list(src.transform)[:6],
                        sources=[f'input:{path.name}'],
                        bands=[BandProvenance(role=src.descriptions[i-1] or f'unknown_{i}', index=i,
                            nodata=src.nodatavals[i-1], current_resolution=max(src.res)) for i in src.indexes])
                with path.open('rb') as source_stream:
                    digest = hashlib.file_digest(source_stream, 'sha256').hexdigest()
                manifests.append({'file': path.name, 'sha256': digest, 'provenance': p.model_dump(mode='json'),
                                  'embedded_scales': list(src.scales), 'embedded_offsets': list(src.offsets),
                                  'note': 'Embedded defaults do not verify radiometry or sensor identity.'})
                planned = [Requirement.model_validate({**r, 'id': f'F{file_no}-{r["id"]}'}) for r in extracted['requirements']]
                assessment = ScientificRemoteSensingService().assess(planned, p)
                recommendations += [d.model_dump(mode='json') for d in assessment.data_requirements]
                for req in assessment.requirements:
                    if req.status != 'executable':
                        requirements.append(req.model_dump(mode='json'))
                        continue
                    op = 'raster_stats' if req.operation == 'statistics' else 'calculate_scientific_index'
                    params = ({'stats': ['count', 'valid_count', 'nodata_count', 'min', 'max', 'mean', 'histogram']} if re.search(r'histogram|هیستوگرام', req.original_text, re.I) else {}) if op == 'raster_stats' else {'method_id': req.operation, 'provenance': p.model_dump(mode='json')}
                    spec = QuerySpec(raw_query=query, goal=req.objective,
                        entities=[EntitySpec(ref='input', kind='raster')],
                        operations=[OperationSpec(op=op, inputs={'raster':'input'}, params=params, output='result')])
                    plan = DeterministicPlanner(PlannerConfig(strict_params=True)).build(spec)
                    payload = {'data': raw.tolist(), 'metadata': {'crs': str(src.crs), 'transform': list(src.transform)[:6], 'nodata': None}}
                    try:
                        execution = executor.execute(plan, initial_inputs={'input':payload})
                        traces.append({'requirement_id':req.id, 'success':execution.success,
                                       'operations':[t.capability_name for t in execution.trace]})
                        if not execution.success:
                            raise ValueError('DAG operation failed')
                        result = execution.outputs['result']
                        filename = req.id + ('.json' if op == 'raster_stats' else '.tif')
                        artifact_path = folder / filename
                        if op == 'raster_stats':
                            _save(artifact_path, result)
                            stats = result['summary']
                            metrics = {'min':stats['global_min'], 'max':stats['global_max'],
                                'mean':float(raw[np.isfinite(raw)].mean()) if np.isfinite(raw).any() else None, 'valid_pixels':stats['total_valid_count']}
                            if not metrics['valid_pixels']:
                                raise ValueError('insufficient valid pixels')
                        else:
                            data = result.data if hasattr(result, 'data') else result['data']
                            meta = result.metadata if hasattr(result, 'metadata') else result['metadata']
                            values = np.asarray(data, dtype='float32').reshape(src.height, src.width)
                            profile = src.profile.copy()
                            profile.update(count=1, dtype='float32', nodata=-9999, compress='deflate')
                            with rasterio.open(artifact_path, 'w', **profile) as dst:
                                dst.write(values, 1)
                                dst.set_band_description(1, req.operation)
                            metrics = meta['statistics']
                        artifact_id = 'artifact-' + req.id
                        artifacts.append({'id':artifact_id, 'path':filename, 'sha256':hashlib.sha256(artifact_path.read_bytes()).hexdigest()})
                        req = Requirement.model_validate({**req.model_dump(), 'status':'completed', 'artifact_ids':[artifact_id]})
                        findings.append({'requirement_id':req.id, 'method_id':req.method_id,
                            'artifact_id':artifact_id, 'evidence_type':'computed', 'computed_data':metrics})
                    except Exception:
                        req = Requirement.model_validate({**req.model_dump(), 'status':'failed', 'artifact_ids':[],
                            'reasons':['اجرای روش شکست خورد یا پیکسل معتبر کافی نبود؛ trace را بررسی کنید.']})
                    requirements.append(req.model_dump(mode='json'))
        method_ids = sorted({f['method_id'] for f in findings})
        report = build_report(summary='گزارش تحلیل علمی و پوشش نیازها',
            methods=[METHODS[m].model_dump(mode='json') for m in method_ids], findings=findings,
            limitations=limitations, unmet_requirements=[r for r in requirements if r['status'] != 'completed'],
            recommended_data=recommendations,
            references=[METHODS[m].model_dump(mode='json') for m in method_ids])
        _save(folder / 'report.json', report)
        (folder / 'report.html').write_text(render_html(report), encoding='utf-8')
        if pdf:
            render_pdf(report, folder / 'report.pdf')
        with (folder / 'requirements.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['id','original_text','operation','status','reasons'])
            writer.writeheader()
            for r in requirements:
                writer.writerow({k: ("'" + str(r[k]) if str(r[k]).lstrip().startswith(('=', '+', '-', '@')) else r[k]) for k in writer.fieldnames})
        result = {'run_id':run_id, 'status':'completed' if all(r['status']=='completed' for r in requirements) else 'partial',
            'requirements':requirements, 'report':report, 'artifacts':artifacts, 'manifests':manifests,
            'planning_audit':extracted['audit'], 'trace':traces, 'output_dir':str(folder)}
        _save(folder / 'result.json', result)
        _save(folder / 'status.json', {'run_id':run_id,'status':result['status']})
        return result
    except Exception:
        _save(folder / 'status.json', {'run_id':run_id,'status':'failed','reason':'validation or reporting failed'})
        raise
