"""Scientific raster acceptance adapters for NDVI, NDMI, and statistics."""

from __future__ import annotations

import math
from typing import Any

from ..execution import json_value

_INDEX_OPS = {"ndvi", "ndmi", "calculate_scientific_index"}
_STATS_OPS = {"raster_stats", "calculate_raster_statistics"}


def register_raster_methods(catalog: dict) -> None:
    catalog.update({op: validate_raster_result for op in _INDEX_OPS | _STATS_OPS})


def _result(status: str, *reasons: str, metrics: dict | None = None) -> dict:
    return {"status": status, "reason_codes": list(reasons), "metrics": metrics or {}}


def _provenance(kwargs: dict):
    from smart_spatial_system.application.services.scientific_remote_sensing import (
        RasterProvenance,
        Requirement,
        ScientificRemoteSensingService,
    )

    operation = str(kwargs.get("method_id") or kwargs.get("operation") or "")
    provenance = kwargs.get("provenance")
    if not isinstance(provenance, (dict, RasterProvenance)):
        return None, operation, _result("inconclusive", "raster_provenance_missing")
    try:
        parsed = RasterProvenance.model_validate(provenance)
    except Exception:
        return None, operation, _result("rejected", "raster_provenance_invalid")
    if operation in {"ndvi", "ndmi"}:
        assessed = ScientificRemoteSensingService().assess(
            [Requirement(id="adaptive", original_text=operation, objective=operation,
                         operation=operation)], parsed
        ).requirements[0]
        if assessed.status != "executable":
            reasons = ["raster_method_not_feasible"] + [
                "raster_" + str(reason).lower().replace(" ", "_").replace("/", "_")
                for reason in assessed.reasons
            ]
            return parsed, operation, _result("inconclusive", *reasons)
        if parsed.acquisition_date is None:
            return parsed, operation, _result("inconclusive", "raster_acquisition_time_missing")
        if not parsed.width or not parsed.height:
            return parsed, operation, _result("inconclusive", "raster_dimensions_missing")
        by_role = {band.role: band for band in parsed.bands}
        for role in ("nir", "red") if operation == "ndvi" else ("nir", "swir1"):
            band = by_role[role]
            if (band.units or "").strip().lower() not in {
                "1", "unitless", "dimensionless", "reflectance"
            }:
                return parsed, operation, _result("inconclusive", "raster_band_units_unverified")
            if band.current_resolution and band.native_resolution and (
                band.current_resolution != band.native_resolution
            ):
                if not any(item.get("band_role") == role for item in parsed.resampling_history):
                    return parsed, operation, _result("inconclusive", "raster_resampling_history_missing")
    elif operation == "statistics":
        if not parsed.width or not parsed.height or not parsed.crs or not parsed.sources:
            return parsed, operation, _result("inconclusive", "raster_statistics_provenance_incomplete")
    else:
        return parsed, operation, _result("rejected", "unsupported_scientific_raster_method")
    return parsed, operation, None


def validate_raster_inputs(node, kwargs: dict[str, Any], goal: dict) -> dict:
    kwargs = {**kwargs, "method_id": kwargs.get("method_id") or node.metadata.get("logical_op")}
    if kwargs["method_id"] in _STATS_OPS:
        kwargs["method_id"] = "statistics"
    parsed, operation, error = _provenance(kwargs)
    if error:
        return error
    requested = (goal.get("measurement") or {}).get("method")
    expected = node.metadata.get("logical_op")
    if expected in _INDEX_OPS and expected not in {operation, "calculate_scientific_index"}:
        return _result("rejected", "raster_method_goal_mismatch")
    if requested and requested not in {operation, "spectral_index", "statistics"}:
        return _result("rejected", "raster_method_goal_mismatch")
    if not getattr(parsed, "transform", None) and not getattr(parsed, "grid_id", None):
        return _result("inconclusive", "raster_grid_provenance_missing")
    return _result("passed", metrics={"method_id": operation,
                                       "method_version": "1.0.0",
                                       "grid_id": parsed.grid_id})


def validate_raster_result(node, kwargs: dict[str, Any], output: Any, goal: dict) -> dict:
    kwargs = {**kwargs, "method_id": kwargs.get("method_id") or node.metadata.get("logical_op")}
    if kwargs["method_id"] in _STATS_OPS:
        kwargs["method_id"] = "statistics"
    input_result = validate_raster_inputs(node, kwargs, goal)
    if input_result["status"] != "passed":
        return input_result
    parsed, operation, _ = _provenance(kwargs)
    value = json_value(output)
    if not isinstance(value, dict):
        return _result("rejected", "raster_output_contract")
    metadata = value.get("metadata") or {}
    if operation == "statistics":
        return _validate_statistics(kwargs, value, metadata, parsed)
    if operation in {"ndvi", "ndmi"}:
        if metadata.get("method_id") != operation or metadata.get("method_version") != "1.0.0":
            return _result("rejected", "raster_method_lineage_mismatch")
        try:
            from smart_spatial_system.application.services.scientific_remote_sensing import (
                RasterProvenance,
            )

            output_provenance = RasterProvenance.model_validate(metadata.get("provenance"))
        except Exception:
            return _result("rejected", "raster_output_provenance_invalid")
        if output_provenance.model_dump(mode="json") != parsed.model_dump(mode="json"):
            return _result("rejected", "raster_provenance_lineage_mismatch")
        data = value.get("data", value.get("array"))
        if not isinstance(data, list) or len(data) != parsed.height or any(
            not isinstance(row, list) or len(row) != parsed.width for row in data
        ):
            return _result("rejected", "raster_pixel_data_shape_invalid")
        nodata = metadata.get("nodata")
        if isinstance(nodata, bool) or not isinstance(nodata, (int, float)):
            return _result("rejected", "raster_nodata_missing")
        valid_pixels = 0
        for row in data:
            for pixel in row:
                if isinstance(pixel, bool) or not isinstance(pixel, (int, float)):
                    return _result("rejected", "raster_pixel_value_invalid")
                if math.isfinite(pixel) and pixel != nodata:
                    valid_pixels += 1
        stats = metadata.get("statistics") or {}
        if not isinstance(stats.get("valid_pixels"), int) or stats["valid_pixels"] <= 0:
            return _result("rejected", "raster_valid_pixel_count_missing")
        if stats["valid_pixels"] > (parsed.width or 0) * (parsed.height or 0):
            return _result("rejected", "raster_valid_pixel_count_invalid")
        if stats["valid_pixels"] != valid_pixels or stats.get("total_pixels") != parsed.width * parsed.height:
            return _result("rejected", "raster_pixel_statistics_mismatch")
        if metadata.get("crs") != parsed.crs:
            return _result("rejected", "raster_crs_lineage_mismatch")
        if parsed.transform is not None and metadata.get("transform") != parsed.transform:
            return _result("rejected", "raster_grid_transform_mismatch")
        quality = parsed.quality
        if quality.cloud_shadow_mask_applied is not True:
            return _result("inconclusive", "raster_quality_mask_unverified")
        return _result("passed", metrics={"method_id": operation, "method_version": "1.0.0",
                                           "valid_pixels": stats["valid_pixels"],
                                           "grid_id": parsed.grid_id})
    return _result("rejected", "unsupported_scientific_raster_method")


def _validate_statistics(kwargs, output, output_metadata, provenance):
    """Reconcile per-band nodata/count claims against the actual input pixel arrays."""
    raster = json_value(kwargs.get("raster"))
    if not isinstance(raster, dict):
        return _result("inconclusive", "raster_statistics_input_unverifiable")
    data = raster.get("data", raster.get("array"))
    if not isinstance(data, list) or not data:
        return _result("rejected", "raster_statistics_pixel_data_missing")
    if isinstance(data[0], list) and data[0] and isinstance(data[0][0], list):
        bands = data
    elif isinstance(data[0], list):
        bands = [data]
    else:
        return _result("rejected", "raster_statistics_pixel_data_shape_invalid")
    height = len(bands[0])
    if height < 1 or any(not isinstance(band, list) or len(band) != height
                          or any(not isinstance(row, list) or len(row) != len(bands[0][0])
                                 for row in band) for band in bands):
        return _result("rejected", "raster_statistics_pixel_data_shape_invalid")
    width = len(bands[0][0])
    if not width or provenance.width != width or provenance.height != height:
        return _result("rejected", "raster_statistics_dimensions_mismatch")
    nodata = kwargs.get("nodata")
    if nodata is None:
        nodata = (raster.get("metadata") or {}).get("nodata")
    if nodata is None and not kwargs.get("valid_mask_applied"):
        return _result("inconclusive", "raster_statistics_nodata_handling_unknown")
    selected = output_metadata.get("selected_bands")
    statistics = output.get("statistics")
    if (not isinstance(selected, list) or not selected or not isinstance(statistics, list)
            or len(selected) != len(statistics)):
        return _result("rejected", "raster_statistics_band_results_invalid")
    total_valid = 0
    for band_number, result in zip(selected, statistics):
        if (isinstance(band_number, bool) or not isinstance(band_number, int)
                or not 1 <= band_number <= len(bands)):
            return _result("rejected", "raster_statistics_band_index_invalid")
        pixels = [pixel for row in bands[band_number - 1] for pixel in row]
        if any(isinstance(pixel, bool) for pixel in pixels):
            return _result("rejected", "raster_statistics_pixel_value_invalid")
        valid = [pixel for pixel in pixels if isinstance(pixel, (int, float))
                 and math.isfinite(pixel) and (nodata is None or pixel != nodata)]
        expected = {"count": len(pixels), "valid_count": len(valid),
                    "nodata_count": len(pixels) - len(valid), "numeric_count": len(valid)}
        if result.get("band_index") != band_number or any(
            result.get(key) != count for key, count in expected.items()
        ):
            return _result("rejected", "raster_statistics_count_mismatch")
        total_valid += len(valid)
    return _result("passed", metrics={"method_id": "statistics", "grid_id": provenance.grid_id,
                                       "band_count": len(selected),
                                       "total_valid_pixels": total_valid})
