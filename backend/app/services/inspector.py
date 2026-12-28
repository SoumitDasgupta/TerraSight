"""Live coordinate spectral probe & classification diagnostic service."""

import ee

from app import config
from app.services import amcbi as amcbi_service
from app.services import change_filters, indices, normalization
from app.services.gee_auth import require_earth_engine
from app.services.imagery import (
    FULL_SPECTRAL_BANDS,
    CloudMaskMode,
    SeasonId,
    build_composite,
    season_window,
)


def classify_hysteresis_state(
    star: float,
    k: float,
    margin: float,
    k_min: float,
    k_max: float,
) -> str:
    """Classify a pixel relative to Eq. 3 core and loose hysteresis bounds."""
    if k > k_max:
        return "water_regime"
    core = star > margin and (k_min + margin) <= k <= k_max
    if core:
        return "decisive_built_up"
    loose = star > -margin and (k_min - margin) <= k <= k_max
    if loose:
        return "marginal_boundary"
    return "decisive_non_built_up"


def diagnose_transition(
    p1_idx: dict[str, float],
    p2_idx: dict[str, float],
    k_min: float,
    k_max: float,
    margin: float,
) -> tuple[str, str]:
    """Determine pixel transition verdict and human-readable scientific diagnosis."""
    z1 = classify_hysteresis_state(p1_idx["amcbi_star"], p1_idx["k"], margin, k_min, k_max)
    z2 = classify_hysteresis_state(p2_idx["amcbi_star"], p2_idx["k"], margin, k_min, k_max)

    b1 = p1_idx["amcbi"] > 0
    b2 = p2_idx["amcbi"] > 0

    if p1_idx["mndwi"] > 0.1 and p2_idx["mndwi"] > 0.1:
        return (
            "persistent_water",
            f"Open water in both periods (MNDWI {p1_idx['mndwi']:.2f} → {p2_idx['mndwi']:.2f}; k > {k_max:.2f}).",
        )

    if margin > 0:
        if z2 == "decisive_built_up" and z1 != "decisive_built_up" and z1 != "marginal_boundary":
            return (
                "confident_gain",
                f"Confident new built-up: Period 1 was decisively non-built-up (k={p1_idx['k']:.3f}, AMCBI*={p1_idx['amcbi_star']:.3f}) and Period 2 cleared bounds with margin (k={p2_idx['k']:.3f}, AMCBI*={p2_idx['amcbi_star']:.3f}).",
            )
        if z1 == "decisive_built_up" and z2 not in ("decisive_built_up", "marginal_boundary"):
            return (
                "loss_instability",
                f"No longer detected (instability): Built-up in Period 1 (k={p1_idx['k']:.3f}) but dropped below bounds in Period 2 (k={p2_idx['k']:.3f}, AMCBI*={p2_idx['amcbi_star']:.3f}).",
            )
        if b1 != b2:
            return (
                "marginal_withheld",
                f"Boundary pixel withheld by ±{margin:.2f} hysteresis margin: raw classification flipped ({'built→non-built' if b1 else 'non-built→built'}), but at least one period sits within the uncertainty zone near k_min={k_min:.2f} or AMCBI*=0.",
            )
    else:
        if b2 and not b1:
            return ("confident_gain", "New built-up detected between Period 1 and Period 2.")
        if b1 and not b2:
            return ("loss_instability", "Built-up in Period 1 no longer detected in Period 2.")

    if b1 and b2:
        return (
            "stable_built_up",
            f"Stable built-up across both periods (k: {p1_idx['k']:.3f} → {p2_idx['k']:.3f}; AMCBI*: {p1_idx['amcbi_star']:.3f} → {p2_idx['amcbi_star']:.3f}).",
        )

    if p2_idx["amcbi_star"] > 0 and p2_idx["k"] < k_min:
        return (
            "bare_soil_rejected",
            f"Bare soil / dry surface eliminated by k-constraint: AMCBI*={p2_idx['amcbi_star']:.3f} (>0), but k={p2_idx['k']:.3f} sits below k_min={k_min:.2f} (NDBI={p2_idx['ndbi']:.3f}).",
        )

    return (
        "persistent_non_built",
        f"Non-built-up (vegetation / soil / water) in both periods (NDVI={p2_idx['ndvi']:.2f}, k={p2_idx['k']:.3f}).",
    )


def inspect_point(
    lon: float,
    lat: float,
    year1: int,
    year2: int,
    *,
    aoi_geojson: dict | None = None,
    cloud_threshold: int = config.DEFAULT_CLOUD_THRESHOLD,
    season: SeasonId = "dry_post_monsoon",
    cloud_mask_mode: CloudMaskMode = "scl",
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
    confidence_margin: float = change_filters.CHANGE_CONFIDENCE_MARGIN,
    normalize_periods: bool = config.NORMALIZE_PERIODS,
) -> dict:
    """Sample Sentinel-2 surface reflectance and spectral indices at a clicked coordinate."""
    require_earth_engine()
    point = ee.Geometry.Point([lon, lat])
    sample_geom = point.buffer(15)
    norm_aoi = ee.Geometry(aoi_geojson) if aoi_geojson else point.buffer(3000)

    start1, end1 = season_window(year1, season)
    start2, end2 = season_window(year2, season)

    c1 = build_composite(
        norm_aoi if normalize_periods else sample_geom,
        start1,
        end1,
        cloud_threshold,
        f"{year1} {season}",
        cloud_mask_mode=cloud_mask_mode,
        bands=FULL_SPECTRAL_BANDS,
    )
    c2 = build_composite(
        norm_aoi if normalize_periods else sample_geom,
        start2,
        end2,
        cloud_threshold,
        f"{year2} {season}",
        cloud_mask_mode=cloud_mask_mode,
        bands=FULL_SPECTRAL_BANDS,
    )

    if normalize_periods:
        c1 = normalization.normalise_to(c1, c2, norm_aoi, 10, bands=FULL_SPECTRAL_BANDS)

    stacked = c1.rename([f"p1_{b}" for b in FULL_SPECTRAL_BANDS]).addBands(
        c2.rename([f"p2_{b}" for b in FULL_SPECTRAL_BANDS])
    )
    vals = stacked.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=sample_geom,
        scale=10,
        tileScale=2,
    ).getInfo()

    if not vals or vals.get("p1_B2") is None or vals.get("p2_B2") is None:
        return {
            "lon": lon,
            "lat": lat,
            "has_data": False,
            "transition": "masked_no_data",
            "explanation": "Cloud-masked or outside valid Sentinel-2 coverage in at least one period.",
        }

    b1 = {band: round(float(vals[f"p1_{band}"]), 4) for band in FULL_SPECTRAL_BANDS if vals.get(f"p1_{band}") is not None}
    b2 = {band: round(float(vals[f"p2_{band}"]), 4) for band in FULL_SPECTRAL_BANDS if vals.get(f"p2_{band}") is not None}

    idx1 = indices.pure_python_indices(b1["B2"], b1["B3"], b1["B4"], b1["B8"], b1["B11"], k_min=k_min, k_max=k_max)
    idx2 = indices.pure_python_indices(b2["B2"], b2["B3"], b2["B4"], b2["B8"], b2["B11"], k_min=k_min, k_max=k_max)

    transition, explanation = diagnose_transition(idx1, idx2, k_min, k_max, confidence_margin)

    return {
        "lon": round(lon, 6),
        "lat": round(lat, 6),
        "has_data": True,
        "periods": {
            "period1": {"year": year1, "start": start1, "end": end1},
            "period2": {"year": year2, "start": start2, "end": end2},
        },
        "period1": {
            "bands": b1,
            "indices": idx1,
            "built_up": idx1["amcbi"] > 0,
            "hysteresis_state": classify_hysteresis_state(idx1["amcbi_star"], idx1["k"], confidence_margin, k_min, k_max),
        },
        "period2": {
            "bands": b2,
            "indices": idx2,
            "built_up": idx2["amcbi"] > 0,
            "hysteresis_state": classify_hysteresis_state(idx2["amcbi_star"], idx2["k"], confidence_margin, k_min, k_max),
        },
        "transition": transition,
        "explanation": explanation,
    }
