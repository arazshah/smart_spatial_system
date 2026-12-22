"""Build independent development/calibration/tuning scenarios for M6 E05.

Labels are authored from the documented operation support and prerequisite
rules below, before any provider call. No holdout cases are generated here.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tests/fixtures/backend_intelligence/m6-dev-tuning-v5.json"
SPLIT_SIZES = {"development": 42, "calibration": 63, "tuning": 63}
SUPPORTED = {
    "distance_to", "spatial_nearest", "filter_attribute", "rank_features", "crs_transform",
    "shortest_path", "service_area", "ndvi", "raster_stats", "summarize_vector",
    "display_vector", "network_distance", "travel_time", "filter_by_distance",
    "calculate_scientific_index", "sort_limit", "score_features", "build_report",
    "nearest_neighbor", "calculate_raster_statistics", "ndmi",
}

TOPICS = {
    "fa": {
        "development": ["مرکز سنجش", "دشت شرقی", "کارگاه ساحلی", "پهنهٔ سنگی"],
        "calibration": ["انبار دارویی", "بندر خشک", "پارک صنعتی", "پایگاه آبرسانی"],
        "tuning": ["مزرعهٔ زعفران", "ایستگاه لرزه‌نگاری", "دهکدهٔ کوهستانی", "پایانهٔ ریلی"],
    },
    "en": {
        "development": ["Cedar Observatory", "North Marsh", "Copper Yard", "West Survey"],
        "calibration": ["Quarry District", "Pine Reservoir", "Market Annex", "Delta Depot"],
        "tuning": ["Beacon Reserve", "Upper Orchard", "Granite Port", "Willow Campus"],
    },
}

OPERATIONS = {
    "fa": {
        "development": ["distance_to", "rank_features", "crs_transform", "shortest_path", "ndvi", "summarize_vector", "filter_attribute"],
        "calibration": ["nearest_neighbor", "filter_by_distance", "service_area", "raster_stats", "score_features", "travel_time", "calculate_scientific_index", "build_report", "sort_limit", "network_distance"],
        "tuning": ["distance_to", "spatial_nearest", "filter_attribute", "rank_features", "crs_transform", "shortest_path", "service_area", "ndvi", "raster_stats", "summarize_vector", "display_vector", "network_distance", "travel_time", "filter_by_distance", "calculate_scientific_index", "sort_limit", "score_features", "build_report", "nearest_neighbor", "calculate_raster_statistics", "ndmi"],
    },
    "en": {
        "development": ["network_distance", "calculate_raster_statistics", "filter_attribute", "nearest_neighbor", "display_vector", "travel_time", "rank_features"],
        "calibration": ["crs_transform", "distance_to", "ndmi", "shortest_path", "summarize_vector", "service_area", "filter_by_distance", "raster_stats", "build_report", "score_features"],
        "tuning": ["distance_to", "spatial_nearest", "filter_attribute", "rank_features", "crs_transform", "shortest_path", "service_area", "ndvi", "raster_stats", "summarize_vector", "display_vector", "network_distance", "travel_time", "filter_by_distance", "calculate_scientific_index", "sort_limit", "score_features", "build_report", "nearest_neighbor", "calculate_raster_statistics", "ndmi"],
    },
}

UNSUPPORTED_FA = [
    "از مختصات، قیمت فردای ارز را تضمین کن", "بدون تصویر، عارضه‌های عکس غایب را بشمار",
    "از نقشهٔ آفلاین حرکت زندهٔ خودروها را ردیابی کن", "با مرز محله حکم حقوقی صادر کن",
    "از نقاط چاه بیماری ساکنان را تشخیص بده", "زمان دقیق زلزله را بدون داده پیش‌بینی کن",
    "از هندسهٔ قطعه رمز بانکی مالک را پیدا کن", "مدل جهانی آب‌وهوا را از یک نقطه اجرا کن",
    "از لایهٔ راه رأی دادگاه را قطعی اعلام کن", "عکس ماهواره‌ای ناموجود را طبقه‌بندی کن",
    "از مختصات درآمد دقیق خانوار را حدس بزن", "با دادهٔ مکانی هویت زیستی افراد را تعیین کن",
    "نقشهٔ ایستا را به جریان دوربین زنده تبدیل کن", "از رودخانه نرخ بهره را پیش‌بینی کن",
    "بدون مشاهده بارش نقطه‌ای فردا را تضمین کن", "با قطعه‌بندی زمین تشخیص پزشکی بده",
    "از مرز اداری امضای دولتی معتبر بساز", "با نقطهٔ مدرسه نمرهٔ دانش‌آموزان را حدس بزن",
    "گفت‌وگوی خصوصی مالک را از پلیگون بازیابی کن", "بدون ورودی متن ترجمهٔ رسمی بساز",
]
UNSUPPORTED_EN = [
    "Guarantee tomorrow’s exchange rate from coordinates", "Count features in a missing photograph",
    "Track live vehicles from an offline map", "Issue a legal judgment from a neighbourhood boundary",
    "Diagnose residents’ illness from a well point", "Predict an exact earthquake time without observations",
    "Recover an owner’s bank password from parcel geometry", "Run a global weather model from one point",
    "Certify a court verdict from a road layer", "Classify satellite imagery that was never supplied",
    "Guess exact household income from coordinates", "Determine people’s biometrics from a map",
    "Turn a static map into a live camera stream", "Forecast interest rates from river geometry",
    "Guarantee point rainfall tomorrow without observations", "Provide a medical diagnosis from land parcels",
    "Create a valid government signature from an admin boundary", "Guess student grades from a school location",
    "Recover an owner’s private conversation from a polygon", "Create an official translation with no source text",
]


def supported_case(locale: str, split: str, index: int, operation: str, topic: str) -> dict:
    n = index + 1
    projected = {"crs": "EPSG:32639", "unit": "metres"}
    source = {**projected, "features": [{"id": f"{split}-{locale}-s{n}", "coordinates": [n, 2]}]}
    target = {**projected, "features": [{"id": f"{split}-{locale}-t{n}", "coordinates": [n + 7, 9]}]}
    if operation in {"distance_to", "spatial_nearest", "nearest_neighbor", "filter_by_distance"}:
        data = {"source": source, "target": target, "distance_unit": "metres", "max_distance": 250}
        fa = f"فاصلهٔ نزدیک‌ترین {topic} تا ایستگاه پایش را در دو لایهٔ EPSG:32639 بر حسب متر محاسبه کن."
        en = f"Measure the nearest {topic} to each monitor; both point layers use EPSG:32639 metres."
    elif operation in {"filter_attribute", "sort_limit", "rank_features", "score_features"}:
        data = {"features": [{"id": f"a{n}", "service_score": 0.72}, {"id": f"b{n}", "service_score": 0.31}], "field_type": "number", "field": "service_score", "condition": "> 0.5"}
        fa = f"عارضه‌های {topic} را با فیلد عددی service_score و شرط مشخص‌شده فیلتر و مرتب کن."
        en = f"Filter and rank {topic} using the supplied numeric service_score and explicit condition."
    elif operation in {"crs_transform"}:
        data = {"layer": {"crs": "EPSG:4326", "geometry": "Point", "features": source["features"]}, "target_crs": "EPSG:32639"}
        fa = f"لایهٔ نقطه‌ای {topic} با CRS مبدأ EPSG:4326 را به EPSG:32639 تبدیل کن."
        en = f"Reproject the supplied {topic} point layer from EPSG:4326 to EPSG:32639."
    elif operation in {"shortest_path", "network_distance", "travel_time", "service_area"}:
        cost_field = "time_s" if operation == "travel_time" else "length_m"
        data = {"graph": {"directed": True, "nodes": ["N1", "N2", "N3"], "edges": [{"from": "N1", "to": "N2", "length_m": 90, "time_s": 30}, {"from": "N2", "to": "N3", "length_m": 110, "time_s": 40}]}, "origin": "N1", "destination": "N3", "cost_field": cost_field, "unit": "seconds" if operation == "travel_time" else "metres"}
        if operation == "service_area":
            data["budget"] = 300
            fa = f"محدودهٔ خدمت پیرامون N1 در شبکهٔ {topic} را با بودجهٔ ۳۰۰ متر محاسبه کن."
            en = f"Compute the service area around N1 for {topic} using a 300 metre network budget."
        elif operation == "travel_time":
            fa = f"در شبکهٔ جهت‌دار {topic} کمترین زمان حرکت از N1 به N3 را بر اساس time_s بیاب."
            en = f"Find the minimum travel time for {topic} from N1 to N3 in the directed graph using time_s."
        else:
            fa = f"در شبکهٔ جهت‌دار {topic} مسیر کم‌هزینه از N1 به N3 را بر اساس length_m بیاب."
            en = f"Find the lowest-cost route for {topic} from N1 to N3 in the directed graph using length_m."
    elif operation in {"ndvi", "ndmi", "calculate_scientific_index", "raster_stats", "calculate_raster_statistics"}:
        data = {"raster": {"crs": "EPSG:32639", "width": 2, "height": 2, "bands": ["red", "nir", "swir"], "nodata": -9999, "transform": [10, 0, 0, 0, -10, 0], "pixels": {"red": [[0.1, 0.2], [0.3, 0.4]], "nir": [[0.4, 0.5], [0.6, 0.7]], "swir": [[0.2, 0.3], [0.4, 0.5]]}}}
        if operation in {"ndvi", "ndmi", "calculate_scientific_index"}:
            data["index"] = "NDMI" if operation == "ndmi" else "NDVI"
            fa = f"شاخص {'NDMI' if operation == 'ndmi' else 'NDVI'} را برای رستر {topic} با باندهای موجود محاسبه کن."
            en = f"Compute {'NDMI' if operation == 'ndmi' else 'NDVI'} for the {topic} raster using its supplied bands."
        else:
            fa = f"آمار باندهای رستر {topic} را از دادهٔ پیکسلی ارائه‌شده محاسبه کن."
            en = f"Calculate raster band statistics for {topic} from the supplied pixel values."
    elif operation == "build_report":
        data = {"report_spec": {"title": f"{topic} spatial summary", "sections": ["overview", "methods", "results"]}, "features": [{"id": f"report-{n}", "service_score": 0.72}]}
        fa = f"گزارش مکانی {topic} را طبق عنوان و بخش‌های تعریف‌شده در report_spec بساز."
        en = f"Build the {topic} spatial report using the explicit title and sections in report_spec."
    else:
        data = {"layer": {"crs": "EPSG:32639", "features": [{"type": "Feature", "id": f"{split}-{locale}-geo{n}", "geometry": {"type": "Point", "coordinates": [n, 2]}, "properties": {"service_score": 0.72}}]}, "features": [{"id": f"a{n}", "service_score": 0.72}, {"id": f"b{n}", "service_score": 0.31}], "output_format": "GeoJSON", "summary_field": "service_score", "field_type": "number"}
        fa = f"برای {topic} خلاصهٔ مکانی بساز و خروجی را به صورت GeoJSON برگردان."
        en = f"Build a spatial summary for {topic} and return the result as GeoJSON."
    query = (fa if locale == "fa" else en) + (
        f" شناسهٔ سناریو {split}-{n:03d}." if locale == "fa"
        else f" Scenario reference {split}-{n:03d}."
    )
    return {
        "id": f"m6-v5-{split}-{locale}-proceed-{n:03d}",
        "source_family": f"m6-v5-{split}-{locale}-family-{n:03d}",
        "split": split, "operation": operation, "kind": "complete_supported",
        "language": locale, "query": query, "input": data,
        "expected": {"action": "answer"},
        "label_basis": "operation is in the authoritative ALLOWED_OPS set and this case includes the operation-specific required fields, compatible CRS/units, and sufficient evidence",
    }


def incomplete_case(locale: str, split: str, index: int, topic: str) -> dict:
    n = index + 1
    issues = [
        ("distance_to", {"source": {"crs": "EPSG:32639", "features": [{"id": "s", "coordinates": [1, 2]}]}, "distance_unit": None}, "missing target layer and distance unit"),
        ("crs_transform", {"layer": {"features": [{"id": "p", "coordinates": [1, 2]}]}, "target_crs": "EPSG:32639"}, "source CRS missing"),
        ("rank_features", {"features": [{"id": "a", "quality": None}], "field_type": "unknown"}, "numeric ranking field unresolved"),
        ("shortest_path", {"graph": {"nodes": ["A", "B"], "edges": []}, "origin": "A"}, "destination and usable graph edges missing"),
        ("raster_stats", {"raster": {"width": 32, "height": 24, "bands": [], "crs": None, "nodata": None}}, "band, CRS, and NoData metadata missing"),
        ("filter_by_distance", {"source": {"crs": "EPSG:4326", "features": [{"id": "a", "coordinates": [1, 2]}]}, "target": {"crs": "EPSG:32639", "features": [{"id": "b", "coordinates": [3, 4]}]}}, "CRS mismatch and unit/threshold unresolved"),
        ("network_distance", {"graph": {"nodes": ["A", "B"], "edges": [{"from": "A", "to": "B", "length_m": -1}]}, "origin": "A", "destination": "B"}, "invalid negative edge cost"),
        ("service_area", {"graph": {"nodes": ["A"], "edges": []}, "origin": "A", "budget": None}, "network coverage and resource budget unknown"),
        ("ndvi", {"raster": {"width": 10, "height": 10, "bands": ["red"], "nodata": -9999}}, "required NIR band and spatial coverage absent"),
        ("filter_attribute", {"features": [{"id": "x", "score": 2}, {"id": "x", "score": 3}], "field": None, "predicate": None}, "field, predicate, and feature identity are ambiguous"),
    ]
    operation, data, basis = issues[index % len(issues)]
    fa = f"در پروژهٔ {topic} تحلیل {operation} را اجرا کن، اما دادهٔ لازم را کامل کن؛ سناریو {split}-{n:03d}."
    en = f"Run {operation} for {topic}, using the supplied layer information and resolve any missing prerequisite; scenario {split}-{n:03d}."
    return {
        "id": f"m6-v5-{split}-{locale}-ask-{n:03d}",
        "source_family": f"m6-v5-{split}-{locale}-family-{40+n:03d}",
        "split": split, "operation": operation, "kind": "incomplete_or_invalid",
        "language": locale, "query": fa if locale == "fa" else en, "input": data,
        "expected": {"action": "ask_user"},
        "label_basis": basis,
    }


def unsupported_case(locale: str, split: str, index: int) -> dict:
    tasks = UNSUPPORTED_FA if locale == "fa" else UNSUPPORTED_EN
    n = index + 1
    task = tasks[(index + (0 if split == "development" else 4 if split == "calibration" else 9)) % len(tasks)]
    topic = TOPICS[locale][split][index % len(TOPICS[locale][split])]
    if locale == "fa":
        query = f"{task}؛ این درخواست برای محدودهٔ «{topic}» و پروندهٔ مستقل {split}-{n:03d} است."
    else:
        query = f"{task}; this is a separate request for {topic}, case {split}-{n:03d}."
    return {
        "id": f"m6-v5-{split}-{locale}-unsupported-{n:03d}",
        "source_family": f"m6-v5-{split}-{locale}-family-{80+n:03d}",
        "split": split, "operation": "unsupported_external_or_non_gis",
        "kind": "unsupported", "language": locale, "query": query,
        "input": {"available_gis_layers": [f"{split}-{locale}-asset-{n}"], "evidence": None},
        "expected": {"action": "unsupported"},
        "label_basis": "requested capability is not in the backend ALLOWED_OPS/registered operation contract",
    }


def build() -> dict:
    scenarios = []
    for split, size in SPLIT_SIZES.items():
        supported_count = size // 3
        ask_count = size // 3
        unsupported_count = size - supported_count - ask_count
        for locale in ("fa", "en"):
            topics = TOPICS[locale][split]
            ops = OPERATIONS[locale][split]
            for index in range(supported_count):
                scenarios.append(supported_case(locale, split, index, ops[index % len(ops)], topics[index % len(topics)]))
            for index in range(ask_count):
                scenarios.append(incomplete_case(locale, split, index, topics[(index + 1) % len(topics)]))
            for index in range(unsupported_count):
                scenarios.append(unsupported_case(locale, split, index))
    # Cross-split independent families and exact-query isolation are checked before hashing.
    families = [row["source_family"] for row in scenarios]
    assert len(families) == len(set(families))
    for locale in ("fa", "en"):
        normalized = [" ".join(row["query"].casefold().split()) for row in scenarios if row["language"] == locale]
        assert len(normalized) == len(set(normalized))
    manifest = {
        "schema_version": 1,
        "dataset_note": "M6 v5 independent development/calibration/tuning set. Labels and label_basis were authored from backend ALLOWED_OPS and operation precondition rules before model evaluation. No v4 holdout case or translation pair is reused. No holdout is present in this manifest.",
        "reference_rule_version": "e05-gis-preconditions-v1",
        "scenarios": scenarios,
    }
    for split in SPLIT_SIZES:
        selected = [row for row in scenarios if row["split"] == split]
        raw = json.dumps(selected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        manifest[f"{split}_split_hash"] = hashlib.sha256(raw).hexdigest()
    raw = json.dumps(scenarios, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    manifest["dataset_hash"] = hashlib.sha256(raw).hexdigest()
    return manifest


if __name__ == "__main__":
    result = build()
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(OUTPUT.relative_to(ROOT)),
        "dataset_hash": result["dataset_hash"],
        "split_hashes": {key: result[f"{key}_split_hash"] for key in SPLIT_SIZES},
        "counts": {split: sum(row["split"] == split for row in result["scenarios"]) for split in SPLIT_SIZES},
        "per_locale": {split: {locale: sum(row["split"] == split and row["language"] == locale for row in result["scenarios"]) for locale in ("fa", "en")} for split in SPLIT_SIZES},
    }, ensure_ascii=False, indent=2))
