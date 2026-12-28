import calendar
from datetime import date
from typing import Literal

import ee

from app import config
from app.exceptions import NoImageryError

COLLECTION_ID = "COPERNICUS/S2_SR_HARMONIZED"
CLOUD_SCORE_PLUS_ID = "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED"

# Earth Engine's Sentinel-2 Level-2A (surface reflectance) archive starts here.
# Level-1C reaches back to 2015, but L2A is what gives us atmospherically
# corrected reflectance, which AMCBI's fixed k constraint depends on.
L2A_ARCHIVE_START = "2017-03-28"

# Sentinel-2 Scene Classification Layer classes to discard.
# 3 = cloud shadow, 8 = cloud medium probability, 9 = cloud high probability,
# 10 = thin cirrus, 11 = snow/ice.
SCL_MASK_CLASSES = [3, 8, 9, 10, 11]

# Surface reflectance bands are stored as integers scaled by 10000.
REFLECTANCE_SCALE = 0.0001

# Blue, Red, NIR, SWIR1 are what AMCBI needs. Green (B3) is carried as well so
# MNDWI and BAEI can run. FULL_SPECTRAL_BANDS adds SWIR2 (B12) for spectral profiling.
AMCBI_BANDS = ["B2", "B3", "B4", "B8", "B11"]
FULL_SPECTRAL_BANDS = ["B2", "B3", "B4", "B8", "B11", "B12"]

DRY_SEASON_START_MONTH = 11
DRY_SEASON_END_MONTH = 2

# Sentinel-2 L2A opens 2017-03-28, so the dry season beginning November 2017 is
# the first one fully covered.
EARLIEST_ANALYSIS_YEAR = 2017

SeasonId = Literal["dry_post_monsoon", "winter_peak", "pre_monsoon", "dry_extended"]
CloudMaskMode = Literal["scl", "cloud_score_plus", "hybrid"]

SEASON_DEFINITIONS: dict[str, dict] = {
    "dry_post_monsoon": {
        "label": "Post-monsoon dry (Nov–Feb)",
        "end_month": 2,
        "description": "Fixed 4-month post-monsoon dry window minimizing vegetation & moisture drift.",
    },
    "winter_peak": {
        "label": "Winter peak dry (Jan–Feb)",
        "end_month": 2,
        "description": "Tight 2-month mid-winter dry window matching peak soil/urban contrast (Paper Fig. 6).",
    },
    "dry_extended": {
        "label": "Extended dry (Nov–Mar)",
        "end_month": 3,
        "description": "5-month dry window for regions with frequent mid-winter cloud cover.",
    },
    "pre_monsoon": {
        "label": "Pre-monsoon dry (Mar–May)",
        "end_month": 5,
        "description": "Matched pre-monsoon window for arid sites or monsoon-shifted climates.",
    },
}


def dry_season_window(year: int) -> tuple[str, str]:
    """The post-monsoon dry season beginning in `year`: 1 Nov to end of Feb."""
    end_year = year + 1
    last_day = calendar.monthrange(end_year, DRY_SEASON_END_MONTH)[1]
    return (
        f"{year}-{DRY_SEASON_START_MONTH:02d}-01",
        f"{end_year}-{DRY_SEASON_END_MONTH:02d}-{last_day:02d}",
    )


def season_window(year: int, season: SeasonId = "dry_post_monsoon") -> tuple[str, str]:
    """Expand a year + matched seasonal preset into exact [start, end] ISO dates."""
    if season == "dry_post_monsoon":
        return dry_season_window(year)
    end_year = year + 1
    if season == "winter_peak":
        last_day = calendar.monthrange(end_year, 2)[1]
        return (f"{end_year}-01-01", f"{end_year}-02-{last_day:02d}")
    if season == "dry_extended":
        return (f"{year}-11-01", f"{end_year}-03-31")
    if season == "pre_monsoon":
        return (f"{end_year}-03-01", f"{end_year}-05-31")
    raise ValueError(f"Unsupported season preset: {season}")


def latest_complete_dry_season_year(today: date | None = None) -> int:
    """The most recent year whose dry season has finished.

    A season that is still open would composite fewer scenes than the one it is
    compared against, which is exactly the imbalance that destabilises the
    classification level.
    """
    today = today or date.today()
    # The season starting in year Y closes at the end of February in Y+1.
    return today.year - 1 if today.month > DRY_SEASON_END_MONTH else today.year - 2


def latest_complete_season_year(
    season: SeasonId = "dry_post_monsoon", today: date | None = None
) -> int:
    """Most recent year whose matched seasonal window has completely elapsed."""
    if season == "dry_post_monsoon":
        return latest_complete_dry_season_year(today)
    today = today or date.today()
    end_month = SEASON_DEFINITIONS[season]["end_month"]
    return today.year - 1 if today.month > end_month else today.year - 2


def _mask_clouds(image: ee.Image) -> ee.Image:
    """Mask cloud, shadow, cirrus and snow pixels using the SCL band."""
    scl = image.select("SCL")
    mask = ee.Image.constant(1)
    for scl_class in SCL_MASK_CLASSES:
        mask = mask.And(scl.neq(scl_class))
    return image.updateMask(mask)


def _mask_cloud_score_plus(image: ee.Image, threshold: float) -> ee.Image:
    """Mask clouds/shadows using Google Cloud Score+ cs_cdf usability score.

    Cloud Score+ preserves bright urban rooftops that rule-based Sen2Cor SCL
    frequently mislabels as medium/high probability cloud.
    """
    return image.updateMask(image.select("cs_cdf").gte(threshold))


def _mask_hybrid(image: ee.Image, threshold: float) -> ee.Image:
    """Hybrid mask: Cloud Score+ rescues bright roofs while SCL guards hard shadows/snow."""
    scl = image.select("SCL")
    cs = image.select("cs_cdf")
    not_snow_or_shadow = scl.neq(11).And(scl.neq(3))
    scl_clear = scl.neq(8).And(scl.neq(9)).And(scl.neq(10)).And(not_snow_or_shadow)
    cs_clear = cs.gte(threshold).And(scl.neq(11))
    return image.updateMask(cs_clear.Or(scl_clear.And(cs.gte(max(0.35, threshold - 0.15)))))


def _filtered_collection(
    aoi: ee.Geometry,
    start: str,
    end: str,
    cloud_threshold: int,
    cloud_mask_mode: CloudMaskMode = "scl",
    cloud_score_threshold: float = config.DEFAULT_CLOUD_SCORE_THRESHOLD,
) -> ee.ImageCollection:
    base = (
        ee.ImageCollection(COLLECTION_ID)
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.lte("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold))
    )
    if cloud_mask_mode in ("cloud_score_plus", "hybrid"):
        cs_plus = ee.ImageCollection(CLOUD_SCORE_PLUS_ID)
        base = base.linkCollection(cs_plus, ["cs_cdf"])
    return base


def build_composite(
    aoi: ee.Geometry,
    start: str,
    end: str,
    cloud_threshold: int,
    period_label: str,
    cloud_mask_mode: CloudMaskMode = "scl",
    cloud_score_threshold: float = config.DEFAULT_CLOUD_SCORE_THRESHOLD,
    bands: list[str] | None = None,
    skip_count_check: bool = False,
) -> ee.Image:
    """Build a cloud-masked median composite for one AOI and date range.

    Uses the HARMONIZED collection so that scenes before and after the
    January 2022 processing baseline change (which introduced a +1000
    reflectance offset) are directly comparable - essential for multi-year
    change detection.
    """
    if end <= L2A_ARCHIVE_START:
        raise NoImageryError(
            f"{period_label} ({start} to {end}) ends before the Sentinel-2 surface reflectance "
            f"archive begins on {L2A_ARCHIVE_START}. Choose a later period."
        )

    selected_bands = bands or AMCBI_BANDS
    collection = _filtered_collection(
        aoi, start, end, cloud_threshold, cloud_mask_mode, cloud_score_threshold
    )

    if not skip_count_check:
        scene_count = collection.size().getInfo()
        if scene_count == 0:
            raise_no_imagery(period_label, start, end, cloud_threshold)

    if cloud_mask_mode == "cloud_score_plus":
        masked = collection.map(lambda img: _mask_cloud_score_plus(img, cloud_score_threshold))
    elif cloud_mask_mode == "hybrid":
        masked = collection.map(lambda img: _mask_hybrid(img, cloud_score_threshold))
    else:
        masked = collection.map(_mask_clouds)

    composite = (
        masked.select(selected_bands)
        .median()
        .multiply(REFLECTANCE_SCALE)
        .clip(aoi)
    )
    return composite


def raise_no_imagery(period_label: str, start: str, end: str, cloud_threshold: int) -> None:
    hint = "Try widening the seasonal preset or raising the cloud threshold."
    if start < L2A_ARCHIVE_START:
        hint = (
            f"Note this period starts before the Sentinel-2 surface reflectance archive "
            f"({L2A_ARCHIVE_START}), so most of it has no data. " + hint
        )
    raise NoImageryError(
        f"No Sentinel-2 scenes found for {period_label} ({start} to {end}) with cloud cover "
        f"under {cloud_threshold}%. {hint}"
    )


def collection_scene_count(
    aoi: ee.Geometry, start: str, end: str, cloud_threshold: int
) -> ee.Number:
    """Lazy Earth Engine count of filtered scenes (for batched metadata round trips)."""
    return (
        ee.ImageCollection(COLLECTION_ID)
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.lte("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold))
        .size()
    )


def native_projection(
    aoi: ee.Geometry, start: str, end: str, cloud_threshold: int | None = None
) -> ee.Projection:
    """The 10 m UTM grid the scenes actually sit on.

    A median composite carries Earth Engine's default 1-degree WGS84 projection,
    not the imagery's. Any neighbourhood or connectivity operation runs in
    whatever projection it inherits, so counting "11 connected pixels" on the
    default grid would measure something else entirely. Reprojecting to the
    scene's own UTM keeps pixel counts honest, and sidesteps the ~9% web-Mercator
    distance stretch at this latitude.

    B2 is used because it is one of the 10 m bands; B11 would give a 20 m grid.
    """
    col = ee.ImageCollection(COLLECTION_ID).filterBounds(aoi).filterDate(start, end)
    if cloud_threshold is not None:
        filtered = col.filter(ee.Filter.lte("CLOUDY_PIXEL_PERCENTAGE", cloud_threshold))
        scene = ee.Image(ee.Algorithms.If(filtered.size().gt(0), filtered.first(), col.first()))
    else:
        scene = ee.Image(col.first())
    return scene.select("B2").projection()
