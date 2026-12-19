"""Scientific method contracts, distinct from planner confidence."""
from dataclasses import dataclass


@dataclass(frozen=True)
class MethodContract:
    id: str
    operation: str
    geometry_type: str
    output_unit: str
    crs_kind: str
    area_of_use: tuple[float, float, float, float] | None
    side_effect: bool
    max_features: int
    validator: str
    cost_class: str
    execution_supported: bool = True
    max_scale_error: float | None = None


def distance_method_catalog():
    """Explicitly distinct distance semantics; no implicit method substitution."""
    return (
        MethodContract("direct_distance", "direct_distance", "Point", "m", "projected", None, False, 100_000, "distance", "low", True, 0.01),
        MethodContract("geodesic_distance", "geodesic_distance", "Point", "m", "geographic", None, False, 100_000, "distance", "medium", False),
        MethodContract("network_distance", "network_distance", "Point", "m", "network", None, False, 50_000, "network", "high", False),
        MethodContract("travel_time", "travel_time", "Point", "seconds", "network", None, False, 50_000, "network", "high", False),
    )
