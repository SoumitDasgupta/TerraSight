"""Wetland encroachment analysis.

Measures built-up change as a function of Euclidean distance from the MNDWI-delineated
water shoreline across 0-500 m, 500-1000 m, 1000-2000 m, and >2000 m rings.
"""

import ee

from app.services import amcbi as amcbi_service
from app.services import change_filters

# MNDWI above this is water. 0.1 rather than 0 keeps damp soil and shadowed
# vegetation out of the lake mask.
MNDWI_WATER_THRESHOLD = 0.1

# A lake must cover at least this many pixels to count, which drops ponds,
# rooftop tanks and speckle from the distance transform.
MIN_WATER_PATCH_PIXELS = 200

# Distance bands from the shoreline, in metres. The last ring is open-ended.
RING_EDGES_M = [500, 1000, 2000]

# The distance transform runs at a coarser scale than the imagery so the
# 2500 m radius stays safely inside Earth Engine's 512 px kernel limit.
DISTANCE_SCALE = 25
MAX_DISTANCE_M = 2500

RINGS_VIS = {
    "min": 1,
    "max": 4,
    "palette": ["ef4444", "f59e0b", "06b6d4", "1e293b"],
}


def water_mask(image: ee.Image) -> ee.Image:
    """Delineate open water using MNDWI = (Green - SWIR1) / (Green + SWIR1)."""
    mndwi = image.normalizedDifference(["B3", "B11"]).rename("mndwi")
    water = mndwi.gt(MNDWI_WATER_THRESHOLD)
    patch_size = water.selfMask().connectedPixelCount(MIN_WATER_PATCH_PIXELS, False)
    return water.And(patch_size.gte(MIN_WATER_PATCH_PIXELS)).unmask(0).rename("water")


def ring_labels(water: ee.Image) -> ee.Image:
    """Label every land pixel with its distance ring from the shoreline.

    Ring 1 is nearest the water. Water pixels themselves are excluded, so lake
    surface never counts as land in any ring.
    """
    coarse = water.projection().atScale(DISTANCE_SCALE)
    distance = (
        water.selfMask()
        .reproject(coarse)
        .distance(ee.Kernel.euclidean(MAX_DISTANCE_M, "meters"), False)
        .rename("distance")
        .unmask(MAX_DISTANCE_M + 1)
    )

    label = ee.Image(len(RING_EDGES_M) + 1)
    for index, edge in reversed(list(enumerate(RING_EDGES_M))):
        label = label.where(distance.lte(edge), index + 1)

    return label.updateMask(water.Not()).rename("ring").toInt()


def ring_definitions() -> list[dict]:
    """Human-readable descriptions of each ring, in order."""
    rings = []
    previous = 0
    for index, edge in enumerate(RING_EDGES_M):
        rings.append({"index": index + 1, "label": f"{previous}-{edge} m from water"})
        previous = edge
    rings.append({"index": len(RING_EDGES_M) + 1, "label": f"beyond {previous} m"})
    return rings


def analyse(
    aoi: ee.Geometry,
    composite1: ee.Image,
    composite2: ee.Image,
    projection: ee.Projection,
    scale: int = 10,
    *,
    built1: ee.Image | None = None,
    built2: ee.Image | None = None,
    gain: ee.Image | None = None,
    loss: ee.Image | None = None,
    k_min: float | None = None,
    k_max: float | None = None,
    confidence_margin: float = change_filters.CHANGE_CONFIDENCE_MARGIN,
    min_pixels: int = change_filters.CHANGE_MIN_PIXELS,
    water1: ee.Image | None = None,
    water2: ee.Image | None = None,
    rings: ee.Image | None = None,
) -> dict:
    """Measure built-up change per distance ring, plus lake area change.

    Accepts pre-computed classification and change masks so callers (like
    change_detection.py) do not duplicate the AMCBI & hysteresis DAG.
    """
    w1 = water1 if water1 is not None else water_mask(composite1)
    w2 = water2 if water2 is not None else water_mask(composite2)
    ring_img = rings if rings is not None else ring_labels(w1)

    if built1 is None or built2 is None or gain is None or loss is None:
        star1, k1 = amcbi_service.constraint_terms(composite1)
        star2, k2 = amcbi_service.constraint_terms(composite2)
        b1 = amcbi_service.built_up_with_margin(star1, k1, 0, k_min=k_min, k_max=k_max)
        b2 = amcbi_service.built_up_with_margin(star2, k2, 0, k_min=k_min, k_max=k_max)
        common = b1.mask().And(b2.mask())
        b1 = b1.updateMask(common)
        b2 = b2.updateMask(common)
        g, l = change_filters.hysteresis_change(
            star1, k1, star2, k2, margin=confidence_margin, k_min=k_min, k_max=k_max
        )
        g, l = change_filters.filter_change(
            g.updateMask(common), l.updateMask(common), projection, min_pixels=min_pixels
        )
    else:
        b1, b2, g, l = built1, built2, gain, loss

    pixel_area = ee.Image.pixelArea()
    stacked = ee.Image.cat(
        [
            pixel_area.multiply(w1).rename("water_p1"),
            pixel_area.multiply(w2).rename("water_p2"),
        ]
    )

    for ring in ring_definitions():
        index = ring["index"]
        in_ring = ring_img.eq(index)
        stacked = stacked.addBands(
            [
                pixel_area.updateMask(in_ring).rename(f"r{index}_land"),
                pixel_area.multiply(b1).updateMask(in_ring).rename(f"r{index}_built1"),
                pixel_area.multiply(b2).updateMask(in_ring).rename(f"r{index}_built2"),
                pixel_area.updateMask(g.And(in_ring)).rename(f"r{index}_gain"),
                pixel_area.updateMask(l.And(in_ring)).rename(f"r{index}_loss"),
            ]
        )

    totals = stacked.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=aoi,
        scale=scale,
        maxPixels=1e10,
        bestEffort=True,
        tileScale=4,
    ).getInfo()

    def km2(key: str) -> float:
        return round((totals.get(key) or 0) / 1e6, 3)

    ring_stats = []
    for ring in ring_definitions():
        index = ring["index"]
        built1_km2 = km2(f"r{index}_built1")
        built2_km2 = km2(f"r{index}_built2")
        land_km2 = km2(f"r{index}_land")
        ring_stats.append(
            {
                "index": index,
                "label": ring["label"],
                "land_km2": land_km2,
                "built_up_km2_period1": built1_km2,
                "built_up_km2_period2": built2_km2,
                "gain_km2": km2(f"r{index}_gain"),
                "loss_km2": km2(f"r{index}_loss"),
                "growth_pct": round((built2_km2 - built1_km2) / built1_km2 * 100, 1)
                if built1_km2 > 0
                else None,
                "built_up_share_period1_pct": round(built1_km2 / land_km2 * 100, 1)
                if land_km2 > 0
                else None,
                "built_up_share_period2_pct": round(built2_km2 / land_km2 * 100, 1)
                if land_km2 > 0
                else None,
            }
        )

    water_p1, water_p2 = km2("water_p1"), km2("water_p2")
    return {
        "has_water": water_p1 > 0 or water_p2 > 0,
        "rings": ring_stats,
        "water": {
            "area_km2_period1": water_p1,
            "area_km2_period2": water_p2,
            "change_km2": round(water_p2 - water_p1, 3),
            "change_pct": round((water_p2 - water_p1) / water_p1 * 100, 1)
            if water_p1 > 0
            else None,
        },
    }
