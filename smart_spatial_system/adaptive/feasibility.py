"""Conservative method feasibility checks."""
import math
from dataclasses import dataclass

from pyproj import CRS, Proj, Transformer
from pyproj.exceptions import CRSError


@dataclass(frozen=True)
class FeasibilityAssessment:
    status: str
    reasons: tuple[str, ...]
    method_id: str | None = None


def _inside(extent, area):
    return extent[0] >= area[0] and extent[1] >= area[1] and extent[2] <= area[2] and extent[3] <= area[3]


def assess_feasibility(problem, profiles, catalog):
    matches = [method for method in catalog if method.operation == problem.get("operation")]
    if len(matches) != 1:
        return FeasibilityAssessment("unknown", ("method_missing_or_ambiguous",))
    method = matches[0]
    reasons = []
    extent = problem.get("extent")
    if not method.execution_supported:
        reasons.append("method_executor_unavailable")
    actual_crs = problem.get("crs") or next((profile.get("crs") for profile in profiles if profile.get("crs")), None)
    if method.crs_kind != "any":
        if not actual_crs:
            reasons.append("crs_unknown")
        else:
            try:
                parsed_crs = CRS.from_user_input(actual_crs)
            except (CRSError, TypeError, ValueError):
                parsed_crs = None
                reasons.append("crs_invalid")
            if parsed_crs is not None and method.crs_kind == "projected" and not parsed_crs.is_projected:
                reasons.append("projected_crs_required")
            if parsed_crs is not None and method.crs_kind == "geographic" and not parsed_crs.is_geographic:
                reasons.append("geographic_crs_required")
            if parsed_crs is not None and method.output_unit == "m" and parsed_crs.is_projected:
                factors = [axis.unit_conversion_factor for axis in parsed_crs.axis_info if axis.unit_conversion_factor]
                if not factors or any(not math.isclose(factor, 1.0, rel_tol=0, abs_tol=1e-9) for factor in factors):
                    reasons.append("metric_crs_unit_incompatible")
                if method.max_scale_error is not None:
                    if not extent:
                        reasons.append("projection_extent_required")
                    else:
                        try:
                            to_geo = Transformer.from_crs(parsed_crs, CRS.from_epsg(4326), always_xy=True)
                            west, south, east, north = to_geo.transform_bounds(*extent, densify_pts=21)
                            area = parsed_crs.area_of_use
                            if area and (west < area.west or east > area.east or
                                         south < area.south or north > area.north):
                                reasons.append("outside_crs_area_of_use")
                            projection = Proj(parsed_crs)
                            sample_points = ((west, south), (west, north), (east, south),
                                             (east, north), ((west + east) / 2, (south + north) / 2))
                            scale_errors = []
                            for longitude, latitude in sample_points:
                                local = projection.get_factors(longitude, latitude)
                                scale_errors.extend((abs(local.meridional_scale - 1),
                                                     abs(local.parallel_scale - 1)))
                            if not all(math.isfinite(error) for error in scale_errors):
                                reasons.append("projection_scale_unknown")
                            elif max(scale_errors) > method.max_scale_error:
                                reasons.append("projection_distortion_exceeded")
                        except (CRSError, TypeError, ValueError, OverflowError):
                            reasons.append("projection_area_assessment_failed")
    if method.area_of_use is not None and (extent is None or not _inside(extent, method.area_of_use)):
        reasons.append("outside_area_of_use")
    if method.crs_kind == "network" and not problem.get("network_available"):
        reasons.append("required_network_missing")
    if method.max_features < 1 or any(p.get("feature_count", 0) > method.max_features for p in profiles):
        reasons.append("method_feature_limit_exceeded")
    allowed_geometry_types = ({"Point", "MultiPoint", "LineString", "MultiLineString"}
                              if method.crs_kind == "network" else {method.geometry_type})
    if method.geometry_type and any(
        (p.get("geometry_types") and any(kind not in allowed_geometry_types for kind in p["geometry_types"]))
        or p.get("geometry_type") not in (None, "Unknown", *allowed_geometry_types)
        for p in profiles
    ):
        reasons.append("geometry_type_incompatible")
    return FeasibilityAssessment("infeasible" if reasons else "feasible", tuple(reasons), method.id)
