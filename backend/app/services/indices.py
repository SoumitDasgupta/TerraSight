"""Comparative spectral built-up & environmental indices from Smitha et al. (2026).

Implements the paper's benchmark indices (Eq. 4-6) alongside ecological diagnostic
indices (NDVI, MNDWI) so users can reproduce Table 3 / Fig. 4 / Fig. 7 head-to-head
comparisons against AMCBI over any AOI.
"""

import ee

from app.services import amcbi as amcbi_service

# Bouzekri et al. (2015) constant L used in Eq. 4 of Smitha et al. (2026).
BAEI_CONSTANT_L = 0.3

# Empirical Sentinel-2 L2A fallback thresholds when Otsu histogram thresholding
# has insufficient variance (e.g., uniform water or single-class tiny AOI).
DEFAULT_NDBI_THRESHOLD = 0.0
DEFAULT_NBI_THRESHOLD = 0.12
DEFAULT_BAEI_THRESHOLD = 1.15

NDBI_VIS = {"min": 0, "max": 1, "palette": ["f97316"]}  # warm orange
NBI_VIS = {"min": 0, "max": 1, "palette": ["a855f7"]}   # violet
BAEI_VIS = {"min": 0, "max": 1, "palette": ["ec4899"]}  # magenta
NDVI_VIS = {"min": -0.2, "max": 0.8, "palette": ["1e293b", "8b6f47", "4d7c0f", "22c55e"]}


def compute_ndbi(image: ee.Image) -> ee.Image:
    """Normalized Difference Built-up Index (Zha et al. 2003, Eq. 6)."""
    return image.normalizedDifference(["B11", "B8"]).rename("NDBI")


def compute_nbi(image: ee.Image) -> ee.Image:
    """New Built-up Index (Jieli et al. 2010, Eq. 5): (Red * SWIR1) / NIR."""
    red = image.select("B4")
    nir = image.select("B8")
    swir1 = image.select("B11")
    safe_nir = nir.where(nir.lte(1e-6), 1e-6)
    return red.multiply(swir1).divide(safe_nir).rename("NBI")


def compute_baei(image: ee.Image, constant_l: float = BAEI_CONSTANT_L) -> ee.Image:
    """Built-up Area Extraction Index (Bouzekri et al. 2015, Eq. 4): (Red + L)/(Green + SWIR1)."""
    green = image.select("B3")
    red = image.select("B4")
    swir1 = image.select("B11")
    denom = green.add(swir1)
    safe_denom = denom.where(denom.lte(1e-6), 1e-6)
    return red.add(constant_l).divide(safe_denom).rename("BAEI")


def compute_ndvi(image: ee.Image) -> ee.Image:
    """Normalized Difference Vegetation Index."""
    return image.normalizedDifference(["B8", "B4"]).rename("NDVI")


def compute_mndwi(image: ee.Image) -> ee.Image:
    """Modified Normalized Difference Water Index."""
    return image.normalizedDifference(["B3", "B11"]).rename("MNDWI")


def otsu_threshold_from_histogram(histogram: dict, fallback: float) -> float:
    """Pure-Python Otsu binary threshold over an Earth Engine histogram dict."""
    counts = histogram.get("histogram") if isinstance(histogram, dict) else None
    means = histogram.get("bucketMeans") if isinstance(histogram, dict) else None
    if not counts or not means or len(counts) != len(means):
        return fallback

    total = sum(counts)
    if total <= 0:
        return fallback

    sum_total = sum(c * m for c, m in zip(counts, means))
    best_var = -1.0
    best_thresh = fallback
    weight_bg = 0.0
    sum_bg = 0.0

    for idx in range(len(counts) - 1):
        weight_bg += counts[idx]
        if weight_bg <= 0:
            continue
        weight_fg = total - weight_bg
        if weight_fg <= 0:
            break
        sum_bg += counts[idx] * means[idx]
        mean_bg = sum_bg / weight_bg
        mean_fg = (sum_total - sum_bg) / weight_fg
        between_var = weight_bg * weight_fg * (mean_bg - mean_fg) ** 2
        if between_var > best_var:
            best_var = between_var
            best_thresh = 0.5 * (means[idx] + means[idx + 1])

    return float(best_thresh)


def compute_all_indices(
    image: ee.Image,
    k_min: float | None = None,
    k_max: float | None = None,
) -> ee.Image:
    """Return stacked band image with AMCBI, AMCBI*, k, NDBI, NBI, BAEI, MNDWI, NDVI."""
    star, k = amcbi_service.constraint_terms(image)
    amcbi = amcbi_service.compute_amcbi(image, k_min=k_min, k_max=k_max)
    return ee.Image.cat(
        [
            amcbi,
            star,
            k,
            compute_ndbi(image),
            compute_nbi(image),
            compute_baei(image),
            compute_mndwi(image),
            compute_ndvi(image),
        ]
    )


def compare_indices(
    aoi: ee.Geometry,
    composite1: ee.Image,
    composite2: ee.Image,
    common_mask: ee.Image,
    k_min: float,
    k_max: float,
    scale: int = 10,
) -> dict:
    """Run head-to-head built-up area & bare-soil divergence benchmark across AMCBI, NDBI, NBI, BAEI.

    Uses Period 2 land (excluding open water) to calibrate Otsu thresholds for NBI and BAEI
    just as described in Smitha et al. (2026), while AMCBI runs threshold-free (`> 0`) and
    NDBI uses its canonical `> 0` boundary.
    """
    mndwi2 = compute_mndwi(composite2)
    land_mask = common_mask.And(mndwi2.lte(0.1))

    nbi1, nbi2 = compute_nbi(composite1), compute_nbi(composite2)
    baei1, baei2 = compute_baei(composite1), compute_baei(composite2)
    ndbi1, ndbi2 = compute_ndbi(composite1), compute_ndbi(composite2)

    # Estimate Otsu thresholds for NBI and BAEI on Period 2 land in one combined reducer call.
    hist_raw = (
        nbi2.addBands(baei2)
        .updateMask(land_mask)
        .reduceRegion(
            reducer=ee.Reducer.histogram(64),
            geometry=aoi,
            scale=max(scale, 20),
            maxPixels=1e8,
            bestEffort=True,
            tileScale=4,
        )
        .getInfo()
    )

    nbi_thresh = round(
        otsu_threshold_from_histogram(hist_raw.get("NBI"), DEFAULT_NBI_THRESHOLD), 4
    )
    baei_thresh = round(
        otsu_threshold_from_histogram(hist_raw.get("BAEI"), DEFAULT_BAEI_THRESHOLD), 4
    )
    # Clamp BAEI threshold away from extreme water spikes.
    if baei_thresh > 1.8:
        baei_thresh = DEFAULT_BAEI_THRESHOLD

    star1, k1 = amcbi_service.constraint_terms(composite1)
    star2, k2 = amcbi_service.constraint_terms(composite2)
    amcbi_b1 = amcbi_service.built_up_with_margin(star1, k1, 0, k_min=k_min, k_max=k_max).updateMask(common_mask)
    amcbi_b2 = amcbi_service.built_up_with_margin(star2, k2, 0, k_min=k_min, k_max=k_max).updateMask(common_mask)

    ndbi_b1 = ndbi1.gt(DEFAULT_NDBI_THRESHOLD).updateMask(common_mask)
    ndbi_b2 = ndbi2.gt(DEFAULT_NDBI_THRESHOLD).updateMask(common_mask)

    nbi_b1 = nbi1.gt(nbi_thresh).And(mndwi2.lte(0.1)).updateMask(common_mask)
    nbi_b2 = nbi2.gt(nbi_thresh).And(mndwi2.lte(0.1)).updateMask(common_mask)

    baei_b1 = baei1.gt(baei_thresh).And(baei1.lt(1.9)).And(mndwi2.lte(0.1)).updateMask(common_mask)
    baei_b2 = baei2.gt(baei_thresh).And(baei2.lt(1.9)).And(mndwi2.lte(0.1)).updateMask(common_mask)

    # Measure bare-soil overestimation: pixels passing NDBI/NBI/BAEI that AMCBI rejects.
    ndbi_excess = ndbi_b2.And(amcbi_b2.Not())
    nbi_excess = nbi_b2.And(amcbi_b2.Not())
    baei_excess = baei_b2.And(amcbi_b2.Not())

    px = ee.Image.pixelArea()
    stacked = ee.Image.cat(
        [
            px.multiply(amcbi_b1).rename("amcbi_p1"),
            px.multiply(amcbi_b2).rename("amcbi_p2"),
            px.multiply(ndbi_b1).rename("ndbi_p1"),
            px.multiply(ndbi_b2).rename("ndbi_p2"),
            px.multiply(nbi_b1).rename("nbi_p1"),
            px.multiply(nbi_b2).rename("nbi_p2"),
            px.multiply(baei_b1).rename("baei_p1"),
            px.multiply(baei_b2).rename("baei_p2"),
            px.updateMask(ndbi_excess.selfMask()).rename("ndbi_excess"),
            px.updateMask(nbi_excess.selfMask()).rename("nbi_excess"),
            px.updateMask(baei_excess.selfMask()).rename("baei_excess"),
        ]
    )

    totals = stacked.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=aoi,
        scale=scale,
        maxPixels=1e9,
        bestEffort=True,
        tileScale=4,
    ).getInfo()

    def km2(key: str) -> float:
        return round((totals.get(key) or 0) / 1e6, 3)

    def entry(name: str, label: str, threshold_desc: str, excess_key: str | None) -> dict:
        p1 = km2(f"{name}_p1")
        p2 = km2(f"{name}_p2")
        net = round(p2 - p1, 3)
        pct = round(net / p1 * 100, 1) if p1 > 0 else None
        return {
            "index": name.upper(),
            "label": label,
            "threshold": threshold_desc,
            "built_up_km2_period1": p1,
            "built_up_km2_period2": p2,
            "net_change_km2": net,
            "net_change_pct": pct,
            "excess_vs_amcbi_km2": km2(excess_key) if excess_key else 0.0,
        }

    items = [
        entry("amcbi", "AMCBI (Constraint-based)", f"AMCBI* > 0 & {k_min:.2f} ≤ k ≤ {k_max:.2f}", None),
        entry("ndbi", "NDBI (Zha et al. 2003)", "> 0.000", "ndbi_excess"),
        entry("nbi", "NBI (Jieli et al. 2010)", f"> {nbi_thresh:.3f} (Otsu)", "nbi_excess"),
        entry("baei", "BAEI (Bouzekri et al. 2015)", f"> {baei_thresh:.3f} (Otsu, L=0.3)", "baei_excess"),
    ]

    comparison_masks = {
        "ndbi_p2": (ndbi_b2.selfMask(), NDBI_VIS),
        "nbi_p2": (nbi_b2.selfMask(), NBI_VIS),
        "baei_p2": (baei_b2.selfMask(), BAEI_VIS),
    }

    return {
        "items": items,
        "thresholds": {
            "AMCBI": {"k_min": k_min, "k_max": k_max},
            "NDBI": {"cutoff": DEFAULT_NDBI_THRESHOLD},
            "NBI": {"cutoff": nbi_thresh, "method": "otsu"},
            "BAEI": {"cutoff": baei_thresh, "L": BAEI_CONSTANT_L, "method": "otsu"},
        },
        "masks": comparison_masks,
    }


def pure_python_indices(
    blue: float, green: float, red: float, nir: float, swir1: float,
    k_min: float = amcbi_service.K_MIN, k_max: float = amcbi_service.K_MAX,
) -> dict[str, float]:
    """Reference pure-Python computation of all spectral indices for a pixel/sample."""
    denom_star = (swir1 + red) + (nir + blue)
    amcbi_star = ((swir1 + red) - (nir + blue)) / denom_star if denom_star > 1e-9 else 0.0
    k = blue / swir1 if swir1 > 1e-9 else 0.0
    amcbi_val = amcbi_star if (amcbi_star > 0 and k_min <= k <= k_max) else -abs(amcbi_star)
    ndbi = (swir1 - nir) / (swir1 + nir) if (swir1 + nir) > 1e-9 else 0.0
    nbi = (red * swir1) / nir if nir > 1e-9 else 0.0
    baei = (red + BAEI_CONSTANT_L) / (green + swir1) if (green + swir1) > 1e-9 else 0.0
    mndwi = (green - swir1) / (green + swir1) if (green + swir1) > 1e-9 else 0.0
    ndvi = (nir - red) / (nir + red) if (nir + red) > 1e-9 else 0.0
    return {
        "amcbi": round(amcbi_val, 5),
        "amcbi_star": round(amcbi_star, 5),
        "k": round(k, 5),
        "ndbi": round(ndbi, 5),
        "nbi": round(nbi, 5),
        "baei": round(baei, 5),
        "mndwi": round(mndwi, 5),
        "ndvi": round(ndvi, 5),
    }
