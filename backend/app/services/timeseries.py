"""Multi-year urban trajectory engine (more than two periods at once)."""

from concurrent.futures import ThreadPoolExecutor

import ee

from app import config
from app.exceptions import AoiTooLargeError
from app.services import amcbi as amcbi_service
from app.services import cache, normalization, wetland
from app.services.gee_auth import require_earth_engine
from app.services.imagery import (
    AMCBI_BANDS,
    CloudMaskMode,
    SeasonId,
    build_composite,
    collection_scene_count,
    season_window,
)

ANALYSIS_SCALE = 10


def run_timeseries(
    aoi_geojson: dict,
    start_year: int,
    end_year: int,
    cloud_threshold: int = config.DEFAULT_CLOUD_THRESHOLD,
    season: SeasonId = "dry_post_monsoon",
    cloud_mask_mode: CloudMaskMode = "scl",
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
    normalize_periods: bool = config.NORMALIZE_PERIODS,
    include_wetland: bool = True,
) -> dict:
    """Compute annual built-up & water trajectory across [start_year..end_year]."""
    cache_key = cache.canonical_cache_key(
        "timeseries",
        {
            "aoi": aoi_geojson,
            "start_year": start_year,
            "end_year": end_year,
            "cloud_threshold": cloud_threshold,
            "season": season,
            "cloud_mask_mode": cloud_mask_mode,
            "k_min": k_min,
            "k_max": k_max,
            "normalize_periods": normalize_periods,
            "include_wetland": include_wetland,
        },
    )
    cached = cache.ANALYSIS_CACHE.get(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    require_earth_engine()
    aoi = ee.Geometry(aoi_geojson)

    years = list(range(start_year, end_year + 1))
    windows = {y: season_window(y, season) for y in years}

    # Check AOI area and all scene counts in a single EE round trip
    meta_dict = ee.Dictionary(
        {
            "area_km2": aoi.area(maxError=1).divide(1e6),
            **{
                f"scenes_{y}": collection_scene_count(aoi, windows[y][0], windows[y][1], cloud_threshold)
                for y in years
            },
        }
    ).getInfo()

    area_km2 = float(meta_dict.get("area_km2") or 0)
    if area_km2 > config.MAX_AOI_KM2:
        raise AoiTooLargeError(
            f"The selected area is {area_km2:,.0f} km2, exceeding {config.MAX_AOI_KM2:,.0f} km2."
        )

    valid_years = [y for y in years if (meta_dict.get(f"scenes_{y}") or 0) > 0]
    if len(valid_years) < 2:
        raise ValueError("Need at least two years with cloud-free Sentinel-2 scenes for a trajectory.")

    ref_year = valid_years[-1]
    ref_composite = build_composite(
        aoi,
        windows[ref_year][0],
        windows[ref_year][1],
        cloud_threshold,
        f"{ref_year} {season}",
        cloud_mask_mode=cloud_mask_mode,
        bands=AMCBI_BANDS,
        skip_count_check=True,
    )

    composites: dict[int, ee.Image] = {}
    for y in valid_years:
        if y == ref_year:
            composites[y] = ref_composite
        else:
            comp = build_composite(
                aoi,
                windows[y][0],
                windows[y][1],
                cloud_threshold,
                f"{y} {season}",
                cloud_mask_mode=cloud_mask_mode,
                bands=AMCBI_BANDS,
                skip_count_check=True,
            )
            if normalize_periods:
                comp = normalization.normalise_to(comp, ref_composite, aoi, ANALYSIS_SCALE, bands=AMCBI_BANDS)
            composites[y] = comp

    # Intersect valid cloud masks across all included years so area series stays strictly comparable
    common_mask = ee.Image.constant(1)
    built_masks: dict[int, ee.Image] = {}
    water_masks: dict[int, ee.Image] = {}
    for y in valid_years:
        star, k = amcbi_service.constraint_terms(composites[y])
        b = amcbi_service.built_up_with_margin(star, k, 0, k_min=k_min, k_max=k_max)
        built_masks[y] = b
        common_mask = common_mask.And(b.mask())
        if include_wetland:
            water_masks[y] = wetland.water_mask(composites[y])

    px = ee.Image.pixelArea()
    bands = [px.updateMask(common_mask).rename("valid_land")]
    rings_img = wetland.ring_labels(water_masks[valid_years[0]]) if include_wetland else None

    for y in valid_years:
        b = built_masks[y].updateMask(common_mask)
        bands.append(px.multiply(b).rename(f"built_{y}"))
        if include_wetland:
            bands.append(px.multiply(water_masks[y].updateMask(common_mask)).rename(f"water_{y}"))
            if rings_img is not None:
                for ring in wetland.ring_definitions():
                    idx = ring["index"]
                    bands.append(
                        px.multiply(b).updateMask(rings_img.eq(idx)).rename(f"r{idx}_built_{y}")
                    )

    totals = (
        ee.Image.cat(bands)
        .reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=aoi,
            scale=ANALYSIS_SCALE,
            maxPixels=1e10,
            bestEffort=True,
            tileScale=8,
        )
        .getInfo()
    )

    def km2(key: str) -> float:
        return round((totals.get(key) or 0) / 1e6, 3)

    valid_area_km2 = km2("valid_land") or round(area_km2, 2)
    base_built = km2(f"built_{valid_years[0]}")

    points = []
    prev_built = None
    for y in valid_years:
        built = km2(f"built_{y}")
        yoy_km2 = round(built - prev_built, 3) if prev_built is not None else 0.0
        yoy_pct = round((built - prev_built) / prev_built * 100, 1) if (prev_built and prev_built > 0) else None
        cum_pct = round((built - base_built) / base_built * 100, 1) if base_built > 0 else None

        ring_breakdown = None
        if include_wetland:
            ring_breakdown = [
                {
                    "index": ring["index"],
                    "label": ring["label"],
                    "built_up_km2": km2(f"r{ring['index']}_built_{y}"),
                }
                for ring in wetland.ring_definitions()
            ]

        points.append(
            {
                "year": y,
                "start": windows[y][0],
                "end": windows[y][1],
                "scene_count": int(meta_dict.get(f"scenes_{y}") or 0),
                "built_up_km2": built,
                "built_up_share_pct": round(built / valid_area_km2 * 100, 2) if valid_area_km2 > 0 else None,
                "yoy_change_km2": yoy_km2,
                "yoy_growth_pct": yoy_pct,
                "cumulative_growth_pct": cum_pct,
                "water_km2": km2(f"water_{y}") if include_wetland else None,
                "rings": ring_breakdown,
            }
        )
        prev_built = built

    result = {
        "aoi_km2": round(area_km2, 2),
        "valid_km2": valid_area_km2,
        "season": season,
        "radiometrically_normalised": normalize_periods,
        "reference_year": ref_year,
        "series": points,
        "cached": False,
    }
    cache.ANALYSIS_CACHE.set(cache_key, result)
    return result
