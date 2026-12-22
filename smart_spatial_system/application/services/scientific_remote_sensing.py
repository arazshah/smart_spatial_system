"""قرارداد علمی و اجرای محدود شاخص‌ها؛ فراخوانی از قابلیت رسمی plugin.

ماسک True پیکسل معتبر است. شاخص‌ها بر بازتابندگی مقیاس‌شده محاسبه می‌شوند؛
هیچ نام سنجنده‌ای جای نگاشت مستند باند در فایل را نمی‌گیرد.
"""
import math
from datetime import date
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

NDVI_SOURCE = 'https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index'
NDMI_SOURCE = 'https://www.usgs.gov/landsat-missions/normalized-difference-moisture-index'
# Conservative central-wavelength sanity bounds, not sensor band identification.
# MSI/OLI documented red/NIR/SWIR1 bands are supported; unspecified stays unknown.
ROLE_WAVELENGTH_NM = {'red': (600, 710), 'nir': (750, 1100), 'swir1': (1500, 1800)}

QUALITY_SOURCE = 'https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands'


class BandProvenance(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: str
    index: int = Field(ge=1)
    wavelength_nm: float | None = Field(default=None, gt=0)
    scale: float | None = Field(default=None, allow_inf_nan=False)
    offset: float | None = Field(default=None, allow_inf_nan=False)
    nodata: float | None = None
    native_resolution: float | None = Field(default=None, gt=0)
    current_resolution: float | None = Field(default=None, gt=0)
    grid_id: str | None = None
    source: str | None = None
    units: str | None = None


    @field_serializer('nodata', when_used='json')
    def serialize_nodata(self, value):
        if value is not None and not math.isfinite(value):
            return 'NaN' if math.isnan(value) else ('Infinity' if value > 0 else '-Infinity')
        return value


class QualityProvenance(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal['unknown', 'provided', 'clear'] = 'unknown'
    cloud_shadow_mask_applied: bool | None = None
    source: str | None = None
    cloud_mask_applied: bool | None = None
    shadow_mask_applied: bool | None = None


class RasterProvenance(BaseModel):
    model_config = ConfigDict(extra='forbid')
    sensor: str | None = None
    product: str | None = None
    acquisition_date: date | None = None
    processing_level: str | None = None
    radiometry: Literal['surface_reflectance', 'toa_reflectance', 'digital_number', 'unknown'] = 'unknown'
    crs: str | None = None
    grid_id: str | None = None
    transform: list[float] | None = None
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    bands: list[BandProvenance] = Field(default_factory=list)
    quality: QualityProvenance = Field(default_factory=QualityProvenance)
    resampling_history: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)

    @model_validator(mode='after')
    def unique_bands(self):
        if len({b.index for b in self.bands}) != len(self.bands) or len({b.role for b in self.bands}) != len(self.bands):
            raise ValueError('duplicate band mapping')
        return self


class MethodDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    version: str = '1.0.0'
    formula: str
    band_roles: tuple[str, ...]
    source_urls: tuple[str, ...]
    objective: str = 'اندازه‌گیری کنتراست بازتابندگی طیفی؛ بدون تشخیص مستقیم ماده'
    preprocessing: tuple[str, ...] = ('بازتابندگی سطحی مستند', 'اعمال scale/offset هر باند', 'هم‌ترازی شبکه', 'حذف nodata، ابر و سایه')
    compatible_sensors: tuple[str, ...] = ('هر سنجنده با باندهای مستند منطبق؛ نگاشت صریح فایل الزامی است',)
    parameters: dict[str, str] = Field(default_factory=lambda: {'denominator': 'nonzero', 'band_mapping': 'explicit'})
    validity_range: tuple[float, float] | None = (-1.0, 1.0)
    validity_notes: str = 'بازه نظری برای بازتابندگی نامنفی؛ مقادیر خارج از بازه تفسیر علمی جداگانه لازم دارند و بریده نمی‌شوند.'
    limitations: tuple[str, ...] = ('شاخص طیفی تشخیص ماده، عیار، ذخیره یا احتمال کانی نیست.',)


METHODS = {
    'statistics': MethodDefinition(id='statistics', formula='descriptive statistics of stored values', band_roles=(), source_urls=('https://gdal.org/en/stable/programs/gdalinfo.html',), objective='آمار توصیفی مقادیر ذخیره‌شده فایل', preprocessing=('حذف nodata و ماسک اعتبار فایل',), compatible_sensors=('همه رسترهای عددی؛ بدون استنتاج سنجنده',), parameters={'execution': 'existing raster_stats DAG capability'}, validity_range=None, validity_notes='واحد و معنی فیزیکی بدون شناسنامه مجهول است.', limitations=('آمار مقادیر ذخیره‌شده جای NDVI یا تحلیل فیزیکی نیست.', 'ماسک ابر و سایه نامعلوم ممکن است بر آمار اثر بگذارد.')),
    'ndvi': MethodDefinition(id='ndvi', formula='(nir-red)/(nir+red)', band_roles=('nir', 'red'), source_urls=(NDVI_SOURCE,)),
    'ndmi': MethodDefinition(id='ndmi', formula='(nir-swir1)/(nir+swir1)', band_roles=('nir', 'swir1'), source_urls=(NDMI_SOURCE,)),
}


class Requirement(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1)
    original_text: str
    objective: str
    operation: str
    requested_outputs: list[str] = Field(default_factory=list)
    status: Literal['executable', 'needs_metadata', 'needs_data', 'unsupported_method', 'failed', 'completed'] = 'needs_metadata'
    method_id: str | None = None
    method_version: str | None = None
    artifact_ids: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)

    @model_validator(mode='after')
    def validate_completion(self):
        if self.status == 'completed':
            method = METHODS.get(self.operation)
            if not method or self.method_id != method.id or self.method_version != method.version or not self.artifact_ids or any(not a.strip() for a in self.artifact_ids):
                raise ValueError('completion requires matching versioned method and artifacts')
        return self


class DataCandidate(BaseModel):
    sensor: str
    product: str
    bands: list[dict[str, Any]]
    processing_quality: str
    acquisition_constraints: list[str]
    complementary_data: list[str]
    reason: str
    remaining_limits: list[str]
    source_urls: list[str]
    source_verification: str = '2026-12-10: این نشانی پیشنهادی در این اجرا بررسی محتوایی نشده؛ دسترسی و مشخصات محصول نیازمند بررسی است.'


def data_candidates(operation: str) -> list[DataCandidate]:
    common = dict(processing_quality='تصحیح اتمسفری مستند، ماسک ابر/سایه، بررسی هم‌ترازی و اثر توپوگرافی', acquisition_constraints=['پوشش محدوده و فصل مناسب، تاریخ معلوم و ابر کم'], complementary_data=['نمونه‌برداری میدانی', 'طیف آزمایشگاهی', 'نقشه زمین‌شناسی'], reason='انتخاب داده متناسب با تفکیک طیفی و مکانی هدف؛ کفایت باید پیش از تحلیل ارزیابی شود.')
    items = [
        DataCandidate(**common, sensor='Sentinel-2 MSI', product='Level-2A surface reflectance', bands=[{'role':'red','wavelength_nm':665,'native_resolution_m':10}, {'role':'nir','wavelength_nm':842,'native_resolution_m':10}, {'role':'swir1','wavelength_nm':1610,'native_resolution_m':20}], remaining_limits=['باندهای SWIR تفکیک ۲۰ متر دارند؛ resampling اطلاعات جدید ایجاد نمی‌کند.', 'شاخص‌ها اثبات نوع یا عیار کانی نیستند.'], source_urls=['https://sentiwiki.copernicus.eu/web/s2-mission'], source_verification='2026-12-10: HTTP 200؛ طول موج B11 و تفکیک ۱۰/۲۰/۶۰ متر در محتوای رسمی بررسی شد؛ دسترسی داده تضمین نیست.'),
        DataCandidate(**common, sensor='Landsat OLI', product='Collection 2 Level-2 surface reflectance', bands=[{'role':'red','wavelength_nm':[640,670],'native_resolution_m':30}, {'role':'nir','wavelength_nm':[850,880],'native_resolution_m':30}, {'role':'swir1','wavelength_nm':[1570,1650],'native_resolution_m':30}], remaining_limits=['پیکسل مخلوط و پوشش گیاهی بر تفسیر اثر می‌گذارند؛ scale/offset محصول مستقل اعمال شود.'], source_urls=['https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-reflectance', 'https://www.usgs.gov/faqs/what-are-band-designations-landsat-satellites'], source_verification='2026-12-10: صفحه رسمی محصول بازتابندگی سطحی HTTP 200؛ دسترسی صحنه و شرایط دانلود جداگانه بررسی شود.'),
        DataCandidate(**common, sensor='ASTER', product='VNIR/SWIR/TIR calibrated products', bands=[{'role':'VNIR','wavelength_nm':[520,860],'native_resolution_m':15}, {'role':'SWIR','wavelength_nm':[1600,2430],'native_resolution_m':30}, {'role':'TIR','wavelength_nm':[8125,11650],'native_resolution_m':90}], remaining_limits=['SWIR از آوریل 2008 به بعد قابل استفاده نیست؛ فقط آرشیو مناسب پیش از خرابی بررسی شود.', 'نیازمند روش کانی‌شناسی مستقل و اعتبارسنجی میدانی است.'], source_urls=['https://asterweb.jpl.nasa.gov/swir-alert.asp', 'https://asterweb.jpl.nasa.gov/characteristics.asp'], source_verification='2026-12-10: هشدار رسمی HTTP 200 و عدم قابلیت استفاده SWIR از آوریل 2008 تأیید شد؛ دسترسی آرشیو تضمین نیست.'),
        DataCandidate(**common, sensor='EMIT', product='L2A reflectance imaging spectroscopy', bands=[{'role':'hyperspectral','wavelength_nm':None,'native_resolution_m':None}], remaining_limits=['پوشش مکانی و کیفیت بازیابی باید بررسی شود؛ طیف سطح معادل عیار یا ذخیره نیست.'], source_urls=['https://earth.jpl.nasa.gov/emit/'], source_verification='2026-12-10: صفحه مأموریت HTTP 200؛ صفحه کاتالوگ محصول 403؛ اعداد طول موج و تفکیک در محتوای بازیابی‌شده تأیید نشد و null است.'),
        DataCandidate(**common, sensor='High-resolution optical', product='تصویر اپتیکی با تفکیک مکانی بالا و شناسنامه ارائه‌دهنده', bands=[{'role':'provider-dependent','wavelength_nm':None,'native_resolution_m':None}], remaining_limits=['تفکیک مکانی بالا جای تفکیک طیفی یا باند SWIR را نمی‌گیرد.', 'طول موج و اندازه پیکسل بدون محصول مشخص مجهول است.'], source_urls=['https://www.usgs.gov/centers/eros/science/commercial-data-availability']),
    ]
    return items if operation not in METHODS else items[:2]


class DataRequirement(BaseModel):
    requirement_id: str
    kind: Literal['metadata', 'supplemental_data'] = 'metadata'
    candidates: list[DataCandidate] = Field(default_factory=list)
    missing: list[str]
    recommendation: str
    source_urls: list[str]
    limitations: list[str] = Field(default_factory=lambda: ['دسترسی، پوشش مکانی/زمانی و مجوز باید جداگانه بررسی شود؛ دانلود یا خرید خودکار نیست.'])


class Assessment(BaseModel):
    requirements: list[Requirement]
    data_requirements: list[DataRequirement]


class IndexResult(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    method_id: str
    method_version: str
    values: np.ndarray
    valid_mask: np.ndarray
    statistics: dict[str, Any]
    provenance: RasterProvenance
    source_urls: list[str]


class ScientificRemoteSensingService:
    def assess(self, requirements: list[Requirement], provenance: RasterProvenance | dict) -> Assessment:
        p = RasterProvenance.model_validate(provenance)
        checked, recommendations = [], []
        if len({r.id for r in requirements}) != len(requirements):
            raise ValueError('duplicate requirement id')
        for r in requirements:
            method = METHODS.get(r.operation)
            missing = []
            if method is None:
                status, missing = 'unsupported_method', ['روش معتبر برای این استنتاج تعریف نشده است.']
            elif r.operation == 'statistics':
                if not p.bands:
                    missing.append('bands')
                if not p.crs or not p.grid_id:
                    missing.append('CRS/grid alignment')
                if not p.sources:
                    missing.append('provenance sources')
                status = 'needs_metadata' if missing else 'executable'
                if not missing and p.quality.status == 'unknown':
                    missing.append('محدودیت: کیفیت ابر/سایه نامعلوم؛ آمار فقط مقادیر ذخیره‌شده است.')
            else:
                by_role = {b.role: b for b in p.bands}
                absent = [role for role in method.band_roles if role not in by_role]
                if absent:
                    missing.append('bands: ' + ', '.join(absent))
                for role in method.band_roles:
                    b = by_role.get(role)
                    if b and b.wavelength_nm is not None:
                        low, high = ROLE_WAVELENGTH_NM[role]
                        if not low <= b.wavelength_nm <= high:
                            missing.append('incompatible wavelength for role: ' + role)
                    if b and (b.scale is None or b.offset is None):
                        missing.append('scale/offset: ' + role)
                if p.radiometry != 'surface_reflectance':
                    missing.append('documented surface_reflectance')
                if not p.sources:
                    missing.append('provenance sources')
                if not p.crs or not p.grid_id:
                    missing.append('CRS/grid alignment')
                grids = {b.grid_id or p.grid_id for b in p.bands if b.role in method.band_roles}
                if len(grids) > 1:
                    missing.append('common grid/resampling')
                if not p.quality.source or not p.quality.source.strip():
                    missing.append('documented quality source')
                if p.quality.status == 'unknown' or p.quality.cloud_shadow_mask_applied is not True:
                    missing.append('quality cloud/shadow mask')
                status = 'needs_data' if absent else ('needs_metadata' if missing else 'executable')
                if not p.bands:
                    status = 'needs_metadata'
            checked.append(Requirement.model_validate({**r.model_dump(), 'status': status, 'reasons': missing, 'artifact_ids': [], 'method_id': method.id if method else None, 'method_version': method.version if method else None}))
            if missing and status != 'executable':
                recommendations.append(DataRequirement(requirement_id=r.id, kind='supplemental_data' if status in ('needs_data', 'unsupported_method') else 'metadata', candidates=data_candidates(r.operation), missing=missing, recommendation='بازتابندگی سطحی مستند با باندهای موردنیاز، scale/offset مستقل و ماسک ابر و سایه فراهم کنید.' if method else 'برای ادعای کانی‌شناسی داده میدانی/آزمایشگاهی و مدل اعتبارسنجی‌شده لازم است.', source_urls=list(method.source_urls) + [QUALITY_SOURCE] if method else [NDMI_SOURCE]))
        return Assessment(requirements=checked, data_requirements=recommendations)

    def execute(self, method_id: str, bands: dict[int, np.ndarray], provenance: RasterProvenance | dict, *, quality_mask: np.ndarray | None = None, valid_mask: np.ndarray | None = None) -> IndexResult:
        if method_id not in ('ndvi', 'ndmi'):
            raise ValueError('index method must be ndvi or ndmi; statistics uses raster_stats DAG')
        p = RasterProvenance.model_validate(provenance)
        req = Requirement(id='execution', original_text=method_id, objective=method_id, operation=method_id)
        assessment = self.assess([req], p).requirements[0]
        if assessment.status != 'executable':
            raise ValueError('; '.join(assessment.reasons))
        method = METHODS[method_id]
        selected = [{b.role: b for b in p.bands}[role] for role in method.band_roles]
        if any(b.index not in bands for b in selected):
            raise ValueError('required band array missing')
        raw = [np.asarray(bands[b.index], dtype=np.float64) for b in selected]
        if raw[0].ndim != 2 or raw[0].shape != raw[1].shape:
            raise ValueError('band shape mismatch')
        if p.width and p.width != raw[0].shape[1] or p.height and p.height != raw[0].shape[0]:
            raise ValueError('provenance shape mismatch')
        valid = np.isfinite(raw[0]) & np.isfinite(raw[1])
        for arr, b in zip(raw, selected):
            if b.nodata is not None:
                valid &= arr != b.nodata
        for supplied_mask in (quality_mask, valid_mask):
            if supplied_mask is not None:
                mask = np.asarray(supplied_mask)
                if mask.shape != valid.shape or mask.dtype != np.bool_:
                    raise ValueError('quality/valid mask must be boolean and match shape')
                valid &= mask
        a, b = [arr * meta.scale + meta.offset for arr, meta in zip(raw, selected)]
        denominator = a + b
        valid &= np.isfinite(a) & np.isfinite(b) & (denominator != 0)
        values = np.full(a.shape, np.nan)
        with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
            np.divide(a - b, denominator, out=values, where=valid)
        valid &= np.isfinite(values)
        values[~valid] = np.nan
        samples = values[valid]
        if not samples.size:
            raise ValueError('insufficient data: no valid pixels after masking')
        stats = {'valid_pixels': int(samples.size), 'total_pixels': int(values.size), 'min': float(samples.min()) if samples.size else None, 'max': float(samples.max()) if samples.size else None, 'mean': float(samples.mean()) if samples.size else None}
        return IndexResult(method_id=method.id, method_version=method.version, values=values, valid_mask=valid, statistics=stats, provenance=p, source_urls=list(method.source_urls))
