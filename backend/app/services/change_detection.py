"""Core bi-temporal change detection pipeline with caching, telemetry, and multi-format export."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from io import StringIO
import json
from uuid import uuid4

import ee

from app import config
from app.exceptions import AoiTooLargeError
from app.services import amcbi as amcbi_service
from app.services import cache, change_filters, indices, normalization
from app.services import wetland as wetland_service
from app.services.gee_auth import require_earth_engine
from app.services.imagery import (
    FULL_SPECTRAL_BANDS,
    CloudMaskMode,
    SeasonId,
    build_composite,
    collection_scene_count,
    native_projection,
    raise_no_imagery,
    season_window,
)

# Flat single-color masked palettes (sync with frontend LayerToggle.jsx & App.css)
_FLAT = {"min": 0, "max": 1}

BUILT_UP_P1_VIS = {**_FLAT, "palette": ["ffc300"]}  # amber, Period 1
BUILT_UP_P2_VIS = {**_FLAT, "palette": ["00e5ff"]}  # cyan, Period 2
GAIN_VIS = {**_FLAT, "palette": ["ff2d2d"]}         # crimson, new built-up
LOSS_VIS = {**_FLAT, "palette": ["9e9e9e"]}         # ash, instability / no longer detected
WATER_VIS = {**_FLAT, "palette": ["1d7fe0"]}        # hydro blue, Period 1 water
WATER_P2_VIS = {**_FLAT, "palette": ["38bdf8"]}     # sky blue, Period 2 water

# True-color RGB visualization for Sentinel-2 surface reflectance
RGB_VIS = {"bands": ["B4", "B3", "B2"], "min": 0.0, "max": 0.3}

ANALYSIS_SCALE = 10

ProgressCallback = Callable[[str, str, int, dict | None], None]


def _tile_url(image: ee.Image, vis_params: dict) -> str:
    """Return an XYZ tile URL template rendered on demand by Earth Engine."""
    return image.getMapId(vis_params)["tile_fetcher"].url_format


def _fetch_tiles_parallel(layer_specs: dict[str, tuple[ee.Image, dict]]) -> dict[str, str]:
    """Fetch Earth Engine MapID tile URLs concurrently."""
    tiles: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(layer_specs)))) as pool:
        futures = {
            pool.submit(_tile_url, img, vis): name
            for name, (img, vis) in layer_specs.items()
        }
        for future in as_completed(futures):
            name = futures[future]
            tiles[name] = future.result()
    return tiles


def _shapefile_urls(aoi: ee.Geometry, layers: dict[str, ee.Image]) -> dict[str, str]:
    """Return one Earth Engine SHP URL per vector layer (parallelized)."""
    def _one(layer_name: str, image: ee.Image) -> tuple[str, str]:
        vectors = image.selfMask().rename("value").reduceToVectors(
            geometry=aoi,
            scale=ANALYSIS_SCALE,
            geometryType="polygon",
            eightConnected=False,
            labelProperty="value",
            reducer=ee.Reducer.countEvery(),
            maxPixels=1e9,
            bestEffort=True,
        )
        url = vectors.getDownloadURL(
            filetype="shp",
            filename=layer_name,
            selectors=["value"],
        )
        return layer_name, url

    urls: dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=min(5, max(1, len(layers)))) as pool:
        futures = [pool.submit(_one, k, v) for k, v in layers.items()]
        for fut in as_completed(futures):
            name, url = fut.result()
            urls[name] = url
    return urls


def _validate_aoi_size(aoi: ee.Geometry) -> float:
    area_km2 = aoi.area(maxError=1).divide(1e6).getInfo()
    if area_km2 > config.MAX_AOI_KM2:
        raise AoiTooLargeError(
            f"The selected area is {area_km2:,.0f} km2, which exceeds the {config.MAX_AOI_KM2:,.0f} km2 "
            "limit for a single analysis. Draw a smaller area."
        )
    return area_km2


def _build_pipeline_images(
    aoi: ee.Geometry,
    year1: int,
    year2: int,
    cloud_threshold: int,
    *,
    season: SeasonId = "dry_post_monsoon",
    cloud_mask_mode: CloudMaskMode = "scl",
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
    confidence_margin: float = change_filters.CHANGE_CONFIDENCE_MARGIN,
    min_pixels: int = change_filters.CHANGE_MIN_PIXELS,
    normalize_periods: bool = config.NORMALIZE_PERIODS,
    skip_count_check: bool = True,
) -> dict:
    start1, end1 = season_window(year1, season)
    start2, end2 = season_window(year2, season)

    composite1 = build_composite(
        aoi, start1, end1, cloud_threshold, f"{year1} {season}",
        cloud_mask_mode=cloud_mask_mode, bands=FULL_SPECTRAL_BANDS, skip_count_check=skip_count_check,
    )
    composite2 = build_composite(
        aoi, start2, end2, cloud_threshold, f"{year2} {season}",
        cloud_mask_mode=cloud_mask_mode, bands=FULL_SPECTRAL_BANDS, skip_count_check=skip_count_check,
    )

    norm_coeffs_ee = None
    if normalize_periods:
        composite1, norm_coeffs_ee = normalization.normalise_with_diagnostics(
            composite1, composite2, aoi, ANALYSIS_SCALE, bands=FULL_SPECTRAL_BANDS
        )

    star1, k1 = amcbi_service.constraint_terms(composite1)
    star2, k2 = amcbi_service.constraint_terms(composite2)

    built_up1 = amcbi_service.built_up_with_margin(star1, k1, 0, k_min=k_min, k_max=k_max)
    built_up2 = amcbi_service.built_up_with_margin(star2, k2, 0, k_min=k_min, k_max=k_max)

    common_mask = built_up1.mask().And(built_up2.mask())
    built_up1 = built_up1.updateMask(common_mask)
    built_up2 = built_up2.updateMask(common_mask)

    change = built_up2.subtract(built_up1)
    gain_raw = change.eq(1)
    loss_raw = change.eq(-1)

    projection = native_projection(aoi, start2, end2, cloud_threshold=cloud_threshold)
    gain, loss = change_filters.hysteresis_change(
        star1, k1, star2, k2, margin=confidence_margin, k_min=k_min, k_max=k_max
    )
    gain = gain.updateMask(common_mask)
    loss = loss.updateMask(common_mask)
    gain, loss = change_filters.filter_change(gain, loss, projection, min_pixels=min_pixels)

    return {
        "start1": start1,
        "end1": end1,
        "start2": start2,
        "end2": end2,
        "composite1": composite1,
        "composite2": composite2,
        "norm_coeffs_ee": norm_coeffs_ee,
        "star1": star1,
        "k1": k1,
        "star2": star2,
        "k2": k2,
        "built_up1": built_up1,
        "built_up2": built_up2,
        "common_mask": common_mask,
        "gain_raw": gain_raw,
        "loss_raw": loss_raw,
        "gain": gain,
        "loss": loss,
        "projection": projection,
    }


def run_change_detection(
    aoi_geojson: dict,
    year1: int,
    year2: int,
    cloud_threshold: int,
    include_wetland: bool = False,
    *,
    season: SeasonId = "dry_post_monsoon",
    cloud_mask_mode: CloudMaskMode = "scl",
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
    confidence_margin: float = change_filters.CHANGE_CONFIDENCE_MARGIN,
    min_pixels: int = change_filters.CHANGE_MIN_PIXELS,
    normalize_periods: bool = config.NORMALIZE_PERIODS,
    include_index_comparison: bool = False,
    include_spectral_layers: bool = False,
    eager_export_urls: bool = False,
    progress_cb: ProgressCallback | None = None,
) -> dict:
    """Detect built-up change between two matched seasonal periods over an AOI."""
    def emit(stage: str, message: str, pct: int, telemetry: dict | None = None) -> None:
        if progress_cb is not None:
            progress_cb(stage, message, pct, telemetry)

    spec_payload = {
        "aoi": aoi_geojson,
        "year1": year1,
        "year2": year2,
        "cloud_threshold": cloud_threshold,
        "include_wetland": include_wetland,
        "season": season,
        "cloud_mask_mode": cloud_mask_mode,
        "k_min": round(k_min, 4),
        "k_max": round(k_max, 4),
        "confidence_margin": round(confidence_margin, 4),
        "min_pixels": min_pixels,
        "normalize_periods": normalize_periods,
        "include_index_comparison": include_index_comparison,
        "include_spectral_layers": include_spectral_layers,
    }

    cache_key = cache.canonical_cache_key("change_detection", spec_payload)
    cached = cache.ANALYSIS_CACHE.get(cache_key)
    if cached is not None and not eager_export_urls:
        emit("cache_hit", "Retrieved verified analysis from cache", 100, {"cached": True})
        return {**cached, "cached": True}

    require_earth_engine()
    emit("validate_aoi", "Validating AOI bounds & querying Sentinel-2 catalog", 10, None)

    aoi = ee.Geometry(aoi_geojson)
    start1, end1 = season_window(year1, season)
    start2, end2 = season_window(year2, season)

    # Single batched metadata round trip for AOI area + scene counts in both periods
    meta = ee.Dictionary(
        {
            "area_km2": aoi.area(maxError=1).divide(1e6),
            "scenes_p1": collection_scene_count(aoi, start1, end1, cloud_threshold),
            "scenes_p2": collection_scene_count(aoi, start2, end2, cloud_threshold),
        }
    ).getInfo()

    area_km2 = float(meta.get("area_km2") or 0.0)
    if area_km2 > config.MAX_AOI_KM2:
        raise AoiTooLargeError(
            f"The selected area is {area_km2:,.0f} km2, which exceeds the {config.MAX_AOI_KM2:,.0f} km2 "
            "limit for a single analysis. Draw a smaller area."
        )

    scenes_p1 = int(meta.get("scenes_p1") or 0)
    scenes_p2 = int(meta.get("scenes_p2") or 0)
    if scenes_p1 == 0:
        raise_no_imagery(f"{year1} {season}", start1, end1, cloud_threshold)
    if scenes_p2 == 0:
        raise_no_imagery(f"{year2} {season}", start2, end2, cloud_threshold)

    emit(
        "compositing",
        f"Compositing {scenes_p1} ({year1}) & {scenes_p2} ({year2}) Sentinel-2 L2A scenes",
        25,
        {"aoi_km2": round(area_km2, 2), "scenes_p1": scenes_p1, "scenes_p2": scenes_p2},
    )

    dag = _build_pipeline_images(
        aoi,
        year1,
        year2,
        cloud_threshold,
        season=season,
        cloud_mask_mode=cloud_mask_mode,
        k_min=k_min,
        k_max=k_max,
        confidence_margin=confidence_margin,
        min_pixels=min_pixels,
        normalize_periods=normalize_periods,
        skip_count_check=True,
    )

    if normalize_periods:
        emit("normalizing", f"Fitting PIF radiometric normalisation ({year1} → {year2})", 42, None)
    else:
        emit("classifying", "Computing AMCBI & hysteresis change filters", 45, None)

    stats = _compute_area_stats(
        aoi,
        dag["built_up1"],
        dag["built_up2"],
        dag["gain"],
        dag["loss"],
        dag["gain_raw"],
        dag["loss_raw"],
        k_min=k_min,
        k_max=k_max,
        confidence_margin=confidence_margin,
        min_pixels=min_pixels,
        normalize_periods=normalize_periods,
        season=season,
        cloud_mask_mode=cloud_mask_mode,
        scene_counts={"period1": scenes_p1, "period2": scenes_p2},
        norm_coeffs_ee=dag["norm_coeffs_ee"],
    )

    emit("rendering_tiles", "Registering Earth Engine raster tile pyramids", 62, None)

    tile_specs: dict[str, tuple[ee.Image, dict]] = {
        "period1_rgb": (dag["composite1"], RGB_VIS),
        "period2_rgb": (dag["composite2"], RGB_VIS),
        "period1_amcbi": (dag["built_up1"].selfMask(), BUILT_UP_P1_VIS),
        "period2_amcbi": (dag["built_up2"].selfMask(), BUILT_UP_P2_VIS),
        "gain": (dag["gain"].selfMask(), GAIN_VIS),
        "loss": (dag["loss"].selfMask(), LOSS_VIS),
    }

    if include_spectral_layers:
        amcbi_p2 = amcbi_service.compute_amcbi(dag["composite2"], k_min=k_min, k_max=k_max).updateMask(dag["common_mask"])
        tile_specs["amcbi_continuous"] = (amcbi_p2, amcbi_service.AMCBI_VIS)
        tile_specs["k_ratio"] = (dag["k2"].updateMask(dag["common_mask"]), amcbi_service.K_RATIO_VIS)

    wetland_result = None
    water1_img = None
    if include_wetland:
        emit("wetland", "Delineating MNDWI shoreline & measuring distance-ring gradient", 76, None)
        water1_img = wetland_service.water_mask(dag["composite1"])
        water2_img = wetland_service.water_mask(dag["composite2"])
        rings_img = wetland_service.ring_labels(water1_img)
        tile_specs["water"] = (water1_img.selfMask(), WATER_VIS)
        tile_specs["water_p2"] = (water2_img.selfMask(), WATER_P2_VIS)
        tile_specs["wetland_rings"] = (rings_img, wetland_service.RINGS_VIS)
        wetland_result = wetland_service.analyse(
            aoi,
            dag["composite1"],
            dag["composite2"],
            dag["projection"],
            scale=ANALYSIS_SCALE,
            built1=dag["built_up1"],
            built2=dag["built_up2"],
            gain=dag["gain"],
            loss=dag["loss"],
            k_min=k_min,
            k_max=k_max,
            confidence_margin=confidence_margin,
            min_pixels=min_pixels,
            water1=water1_img,
            water2=water2_img,
            rings=rings_img,
        )

    index_comparison_result = None
    if include_index_comparison:
        emit("benchmark", "Benchmarking AMCBI against NDBI, NBI & BAEI", 88, None)
        comp_out = indices.compare_indices(
            aoi,
            dag["composite1"],
            dag["composite2"],
            dag["common_mask"],
            k_min=k_min,
            k_max=k_max,
            scale=ANALYSIS_SCALE,
        )
        index_comparison_result = {
            "items": comp_out["items"],
            "thresholds": comp_out["thresholds"],
        }
        for key, (img, vis) in comp_out["masks"].items():
            tile_specs[key] = (img, vis)

    tiles = _fetch_tiles_parallel(tile_specs)

    analysis_id = uuid4().hex
    export_spec = {**spec_payload, "analysis_id": analysis_id}

    export_urls: dict[str, str] = {}
    if eager_export_urls:
        export_layers = {
            f"built_up_{year1}": dag["built_up1"],
            f"built_up_{year2}": dag["built_up2"],
            "new_built_up": dag["gain"],
            "no_longer_detected": dag["loss"],
        }
        if include_wetland and water1_img is not None:
            export_layers["water"] = water1_img
        export_urls = _shapefile_urls(aoi, export_layers)

    result = {
        "analysis_id": analysis_id,
        "tiles": tiles,
        "export_urls": export_urls,
        "stats": stats,
        "aoi_km2": round(area_km2, 2),
        "periods": {
            "period1": {"year": year1, "start": start1, "end": end1},
            "period2": {"year": year2, "start": start2, "end": end2},
        },
        "wetland": wetland_result,
        "index_comparison": index_comparison_result,
        "cached": False,
    }

    cache.EXPORT_SPEC_CACHE.set(analysis_id, {"spec": spec_payload, "result": result})
    if not eager_export_urls:
        cache.ANALYSIS_CACHE.set(cache_key, result)

    emit("complete", "Analysis complete", 100, {"analysis_id": analysis_id})
    return result


def generate_export_urls_for_spec(spec: dict, export_format: str = "shapefile") -> dict:
    """Materialize Earth Engine download URLs (Shapefile, GeoJSON, or GeoTIFF) on demand."""
    require_earth_engine()
    aoi = ee.Geometry(spec["aoi"])
    dag = _build_pipeline_images(
        aoi,
        spec["year1"],
        spec["year2"],
        spec["cloud_threshold"],
        season=spec["season"],
        cloud_mask_mode=spec["cloud_mask_mode"],
        k_min=spec["k_min"],
        k_max=spec["k_max"],
        confidence_margin=spec["confidence_margin"],
        min_pixels=spec["min_pixels"],
        normalize_periods=spec["normalize_periods"],
        skip_count_check=True,
    )

    year1, year2 = spec["year1"], spec["year2"]

    if export_format == "geotiff":
        # Pack binary masks + continuous AMCBI + water into a single lightweight Int16/Float32 GeoTIFF stack
        # Scale coarsened automatically if AOI > 300 km2 so synchronous getDownloadURL stays < 32 MB.
        area_km2 = float(aoi.area(maxError=10).divide(1e6).getInfo() or 100)
        export_scale = 10 if area_km2 <= 250 else 20 if area_km2 <= 1000 else 30

        stack = ee.Image.cat(
            [
                dag["built_up1"].unmask(0).toByte().rename(f"built_up_{year1}"),
                dag["built_up2"].unmask(0).toByte().rename(f"built_up_{year2}"),
                dag["gain"].unmask(0).toByte().rename("new_built_up"),
                dag["loss"].unmask(0).toByte().rename("no_longer_detected"),
                wetland_service.water_mask(dag["composite1"]).unmask(0).toByte().rename("water_p1"),
            ]
        ).clip(aoi)

        geotiff_url = stack.getDownloadURL(
            {
                "name": f"mapmaxxing_{year1}_{year2}",
                "region": aoi,
                "scale": export_scale,
                "format": "ZIPPED_GEO_TIFF",
                "filePerBand": True,
            }
        )
        return {"format": "geotiff", "scale_m": export_scale, "urls": {"raster_stack": geotiff_url}}

    layers = {
        f"built_up_{year1}": dag["built_up1"],
        f"built_up_{year2}": dag["built_up2"],
        "new_built_up": dag["gain"],
        "no_longer_detected": dag["loss"],
    }
    if spec.get("include_wetland"):
        layers["water"] = wetland_service.water_mask(dag["composite1"])

    if export_format == "geojson":
        def _one_geojson(name: str, image: ee.Image) -> tuple[str, str]:
            vectors = image.selfMask().rename("value").reduceToVectors(
                geometry=aoi,
                scale=max(ANALYSIS_SCALE, 20),
                geometryType="polygon",
                eightConnected=False,
                labelProperty="value",
                reducer=ee.Reducer.countEvery(),
                maxPixels=1e8,
                bestEffort=True,
            )
            return name, vectors.getDownloadURL(filetype="geojson", filename=name, selectors=["value"])

        urls: dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=5) as pool:
            for name, url in [f.result() for f in [pool.submit(_one_geojson, k, v) for k, v in layers.items()]]:
                urls[name] = url
        return {"format": "geojson", "urls": urls}

    return {"format": "shapefile", "urls": _shapefile_urls(aoi, layers)}


def build_csv_report(result: dict) -> str:
    """Format an analysis result payload as a clean analytical CSV report."""
    buf = StringIO()
    writer = csv.writer(buf)
    stats = result.get("stats", {})
    periods = result.get("periods", {})
    p1 = periods.get("period1", {})
    p2 = periods.get("period2", {})

    writer.writerow(["Section", "Metric", "Value", "Unit_Or_Notes"])
    writer.writerow(["Metadata", "Period 1", f"{p1.get('year')} ({p1.get('start')} to {p1.get('end')})", ""])
    writer.writerow(["Metadata", "Period 2", f"{p2.get('year')} ({p2.get('start')} to {p2.get('end')})", ""])
    writer.writerow(["Metadata", "AOI Area", result.get("aoi_km2"), "km2"])
    writer.writerow(["Metadata", "Season Window", stats.get("season", "dry_post_monsoon"), "Matched calendar"])
    writer.writerow(["Metadata", "Cloud Mask Mode", stats.get("cloud_mask_mode", "scl"), ""])
    writer.writerow(["Parameters", "AMCBI k_min", stats.get("k_min", config.AMCBI_K_MIN), "Blue/SWIR1 lower bound"])
    writer.writerow(["Parameters", "AMCBI k_max", stats.get("k_max", config.AMCBI_K_MAX), "Blue/SWIR1 upper bound"])
    writer.writerow(["Parameters", "Hysteresis Margin", stats.get("change_confidence_margin"), ""])
    writer.writerow(["Parameters", "Min Mapping Unit", stats.get("min_change_unit_m2"), "m2"])
    writer.writerow(["Parameters", "PIF Radiometric Normalisation", stats.get("radiometrically_normalised"), ""])

    writer.writerow(["Summary", "Built-up Period 1", stats.get("built_up_km2_period1"), "km2"])
    writer.writerow(["Summary", "Built-up Period 2", stats.get("built_up_km2_period2"), "km2"])
    writer.writerow(["Summary", "Net Change", stats.get("net_change_km2"), "km2"])
    writer.writerow(["Summary", "Net Change %", stats.get("net_change_pct"), "%"])
    writer.writerow(["Summary", "Confident Gain", stats.get("gain_km2"), "km2"])
    writer.writerow(["Summary", "No Longer Detected (Error Estimate)", stats.get("loss_km2"), "km2"])
    writer.writerow(["Summary", "Unfiltered Gain", stats.get("gain_km2_unfiltered"), "km2"])
    writer.writerow(["Summary", "Unfiltered Loss", stats.get("loss_km2_unfiltered"), "km2"])
    writer.writerow(["Summary", "Raw Change Rejected", stats.get("change_filtered_pct"), "%"])

    wetland = result.get("wetland")
    if wetland:
        w = wetland.get("water", {})
        writer.writerow(["Water", "Open Water Period 1", w.get("area_km2_period1"), "km2"])
        writer.writerow(["Water", "Open Water Period 2", w.get("area_km2_period2"), "km2"])
        writer.writerow(["Water", "Water Surface Change", w.get("change_km2"), f"{w.get('change_pct')}% (lake-level sensitive)"])
        for r in wetland.get("rings", []):
            writer.writerow([
                "Wetland Ring",
                r.get("label"),
                f"growth={r.get('growth_pct')}%",
                f"land={r.get('land_km2')} km2; p1={r.get('built_up_km2_period1')} km2 ({r.get('built_up_share_period1_pct')}%); p2={r.get('built_up_km2_period2')} km2 ({r.get('built_up_share_period2_pct')}%)",
            ])

    comp = result.get("index_comparison")
    if comp:
        for item in comp.get("items", []):
            writer.writerow([
                "Index Benchmark",
                item.get("index"),
                f"p1={item.get('built_up_km2_period1')} km2 -> p2={item.get('built_up_km2_period2')} km2",
                f"net={item.get('net_change_pct')}%; excess_vs_amcbi={item.get('excess_vs_amcbi_km2')} km2; threshold={item.get('threshold')}",
            ])

    return buf.getvalue()


def _compute_area_stats(
    aoi: ee.Geometry,
    built_up1: ee.Image,
    built_up2: ee.Image,
    gain: ee.Image,
    loss: ee.Image,
    gain_raw: ee.Image,
    loss_raw: ee.Image,
    *,
    k_min: float,
    k_max: float,
    confidence_margin: float,
    min_pixels: int,
    normalize_periods: bool,
    season: str,
    cloud_mask_mode: str,
    scene_counts: dict[str, int],
    norm_coeffs_ee: ee.Dictionary | None,
) -> dict:
    """Sum the area of each layer + resolve normalization coefficients in one Earth Engine round trip."""
    pixel_area = ee.Image.pixelArea()
    stacked = (
        pixel_area.multiply(built_up1).rename("built_up_period1")
        .addBands(pixel_area.multiply(built_up2).rename("built_up_period2"))
        .addBands(pixel_area.updateMask(gain.selfMask()).rename("gain"))
        .addBands(pixel_area.updateMask(loss.selfMask()).rename("loss"))
        .addBands(pixel_area.updateMask(gain_raw.selfMask()).rename("gain_raw"))
        .addBands(pixel_area.updateMask(loss_raw.selfMask()).rename("loss_raw"))
    )

    area_dict = stacked.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=aoi,
        scale=ANALYSIS_SCALE,
        maxPixels=1e9,
        bestEffort=True,
        tileScale=4,
    )

    payload_ee = ee.Dictionary(
        {
            "areas": area_dict,
            "norm_coeffs": norm_coeffs_ee if norm_coeffs_ee is not None else ee.Dictionary({}),
        }
    ).getInfo()

    result = payload_ee.get("areas") or {}
    raw_coeffs = payload_ee.get("norm_coeffs") or {}
    norm_coeffs = {
        band: {
            "gain": round(float(vals.get("gain", 1.0)), 4),
            "offset": round(float(vals.get("offset", 0.0)), 5),
        }
        for band, vals in raw_coeffs.items()
        if isinstance(vals, dict)
    }

    def km2(key: str) -> float:
        return round((result.get(key) or 0) / 1e6, 3)

    built1 = km2("built_up_period1")
    built2 = km2("built_up_period2")
    net_change = round(built2 - built1, 3)
    net_change_pct = round((net_change / built1) * 100, 1) if built1 > 0 else None

    gain_km2, loss_km2 = km2("gain"), km2("loss")
    gain_raw_km2, loss_raw_km2 = km2("gain_raw"), km2("loss_raw")

    raw_total = gain_raw_km2 + loss_raw_km2
    filtered_out_pct = (
        round((raw_total - gain_km2 - loss_km2) / raw_total * 100, 1) if raw_total > 0 else None
    )

    return {
        "built_up_km2_period1": built1,
        "built_up_km2_period2": built2,
        "gain_km2": gain_km2,
        "loss_km2": loss_km2,
        "gain_km2_unfiltered": gain_raw_km2,
        "loss_km2_unfiltered": loss_raw_km2,
        "net_change_km2": net_change,
        "net_change_pct": net_change_pct,
        "min_change_unit_m2": change_filters.min_change_unit_m2(ANALYSIS_SCALE, min_pixels=min_pixels),
        "change_filtered_pct": filtered_out_pct,
        "change_confidence_margin": confidence_margin,
        "radiometrically_normalised": normalize_periods,
        "loss_is_error_estimate": True,
        "k_min": k_min,
        "k_max": k_max,
        "min_pixels": min_pixels,
        "season": season,
        "cloud_mask_mode": cloud_mask_mode,
        "scene_counts": scene_counts,
        "normalization_coefficients": norm_coeffs,
    }
