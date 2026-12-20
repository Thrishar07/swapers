"""Geographic distance and compatibility scoring utilities (pure Python)."""

import math

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(EARTH_RADIUS_KM * c, 2)


def geo_compatibility(
    *,
    lat1: float | None,
    lon1: float | None,
    city1: str,
    radius1_km: int,
    lat2: float | None,
    lon2: float | None,
    city2: str,
    radius2_km: int,
) -> tuple[float, float | None, str]:
    """
    Compute location score in [0, 1], optional distance_km, and readable explanation.
    Uses Haversine when both coordinates exist, and falls back to normalized city match.
    """
    if (
        lat1 is not None
        and lon1 is not None
        and lat2 is not None
        and lon2 is not None
    ):
        dist = haversine_km(lat1, lon1, lat2, lon2)
        max_allowed = max(1, min(radius1_km, radius2_km))
        if dist <= max_allowed:
            # Smooth decay: 1.0 at 0 km -> 0.55 at boundary of mutually accepted radius
            score = 1.0 - 0.45 * (dist / max_allowed)
            return round(score, 4), dist, f"{dist:.1f} km apart (within both users' {max_allowed} km radius)"
        # Beyond radius: sharp but non-zero decay up to 3x radius
        overflow = (dist - max_allowed) / max_allowed
        score = max(0.05, 0.55 - 0.25 * overflow)
        return round(score, 4), dist, f"{dist:.1f} km apart (beyond preferred {max_allowed} km radius)"

    c1 = (city1 or "").strip().lower()
    c2 = (city2 or "").strip().lower()
    if c1 and c2 and c1 == c2:
        return 0.88, None, f"Same city ({city1.strip()})"
    if c1 and c2:
        return 0.40, None, f"Different cities ({city1.strip()} ↔ {city2.strip()})"
    return 0.50, None, "Location not fully specified"
