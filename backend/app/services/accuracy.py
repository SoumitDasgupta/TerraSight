"""Accuracy assessment, Pontius disagreement, and spectral separability engine.

Implements all quantitative evaluation metrics from Smitha et al. (Applied Geomatics 2026):
  - Spectral Discrimination Index (SDI, Eq. 7)
  - Bhattacharyya Distance (BD)
  - Jeffries-Matusita Distance (JD, both normalized [0, 2] and sqrt [0, sqrt(2)] scales)
  - Overall Agreement (OA%), F1 Score, Precision, Recall
  - Pontius & Millones (2011) Quantity Disagreement & Allocation Disagreement
  - Pairwise Pearson correlation matrix across AMCBI, BAEI, NBI, NDBI
  - Automated L2A k_min calibration from labeled Built-up & Bare Soil samples
"""

import math
from statistics import mean, stdev

import ee

from app.services import amcbi as amcbi_service
from app.services import indices as indices_service
from app.services.gee_auth import require_earth_engine
from app.services.imagery import (
    FULL_SPECTRAL_BANDS,
    CloudMaskMode,
    SeasonId,
    build_composite,
    season_window,
)

SAMPLE_BUFFER_M = 30
SAMPLE_SCALE = 10


def _safe_mean_sd(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    if len(values) == 1:
        return float(values[0]), 1e-4
    sd = stdev(values)
    return float(mean(values)), max(float(sd), 1e-4)


def compute_sdi(group1: list[float], group2: list[float]) -> float:
    """Eq. 7: SDI = |mu1 - mu2| / (sigma1 + sigma2). > 1 indicates effective separation."""
    if not group1 or not group2:
        return 0.0
    m1, s1 = _safe_mean_sd(group1)
    m2, s2 = _safe_mean_sd(group2)
    denom = s1 + s2
    return round(abs(m1 - m2) / denom, 4) if denom > 0 else 0.0


def compute_bhattacharyya(group1: list[float], group2: list[float]) -> float:
    """1D Gaussian Bhattacharyya distance between two class index distributions."""
    if not group1 or not group2:
        return 0.0
    m1, s1 = _safe_mean_sd(group1)
    m2, s2 = _safe_mean_sd(group2)
    v1 = s1 * s1
    v2 = s2 * s2
    term1 = 0.25 * math.log(0.25 * ((v1 / v2) + (v2 / v1) + 2.0))
    term2 = 0.25 * (((m1 - m2) ** 2) / (v1 + v2))
    return round(term1 + term2, 4)


def compute_jeffries_matusita(bd: float, *, sqrt_scale: bool = False) -> float:
    """Jeffries-Matusita distance from Bhattacharyya distance.

    Standard form J = 2 * (1 - exp(-BD)) spans [0, 2]; the sqrt convention
    JM = sqrt(2 * (1 - exp(-BD))) spans [0, sqrt(2) ~= 1.414] (matches Paper Table 2).
    """
    val = 2.0 * (1.0 - math.exp(-max(0.0, bd)))
    if sqrt_scale:
        val = math.sqrt(max(0.0, val))
    return round(val, 4)


def compute_pearson_r(xs: list[float], ys: list[float]) -> float:
    """Sample Pearson correlation coefficient r in [-1, 1]."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return 0.0
    mx, my = mean(xs), mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x <= 1e-12 or den_y <= 1e-12:
        return 0.0
    return round(num / (den_x * den_y), 4)


def compute_confusion_metrics(y_true: list[bool], y_pred: list[bool]) -> dict:
    """Compute confusion matrix, OA%, F1, Precision, Recall, and Pontius disagreements."""
    n = len(y_true)
    if n == 0 or n != len(y_pred):
        return {
            "tp": 0,
            "fp": 0,
            "fn": 0,
            "tn": 0,
            "overall_agreement_pct": 0.0,
            "quantity_disagreement_pct": 0.0,
            "allocation_disagreement_pct": 0.0,
            "f1_score": 0.0,
            "precision": 0.0,
            "recall": 0.0,
        }

    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)

    oa = (tp + tn) / n * 100.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    # Pontius & Millones (2011) Quantity & Allocation Disagreement for 2-class matrix
    # Class 1 = built-up, Class 2 = non-built-up
    # |p_{+1} - p_{1+}| for both classes divided by 2 equals |fp - fn| / n
    quantity = abs(fp - fn) / n * 100.0
    total_disagreement = (fp + fn) / n * 100.0
    allocation = max(0.0, total_disagreement - quantity)

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "overall_agreement_pct": round(oa, 2),
        "quantity_disagreement_pct": round(quantity, 2),
        "allocation_disagreement_pct": round(allocation, 2),
        "f1_score": round(f1, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
    }


def evaluate_samples_pure(
    extracted_samples: list[dict],
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
    nbi_threshold: float = indices_service.DEFAULT_NBI_THRESHOLD,
    baei_threshold: float = indices_service.DEFAULT_BAEI_THRESHOLD,
) -> dict:
    """Compute separability, accuracy, correlation, and calibration from extracted sample rows."""
    if not extracted_samples:
        raise ValueError("No valid cloud-free sample pixels were found at the provided coordinates.")

    enriched = []
    for row in extracted_samples:
        idx = indices_service.pure_python_indices(
            blue=row["B2"],
            green=row["B3"],
            red=row["B4"],
            nir=row["B8"],
            swir1=row["B11"],
            k_min=k_min,
            k_max=k_max,
        )
        enriched.append({**row, **idx})

    classes = ("built_up", "bare_soil", "vegetation", "water")
    by_class = {c: [r for r in enriched if r["label"] == c] for c in classes}

    built_rows = by_class["built_up"]
    non_built_rows = [r for r in enriched if r["label"] != "built_up"]
    y_true = [r["label"] == "built_up" for r in enriched]

    index_defs = [
        ("AMCBI", "amcbi", lambda r: r["amcbi"] > 0),
        ("NDBI", "ndbi", lambda r: r["ndbi"] > indices_service.DEFAULT_NDBI_THRESHOLD),
        ("NBI", "nbi", lambda r: r["nbi"] > nbi_threshold),
        ("BAEI", "baei", lambda r: r["baei"] > baei_threshold and r["baei"] < 1.9),
    ]

    separability = {}
    accuracy = {}
    for display_name, key, pred_fn in index_defs:
        built_vals = [r[key] for r in built_rows]
        sep_for_idx = {}
        for other_cls in ("bare_soil", "vegetation", "water"):
            other_vals = [r[key] for r in by_class[other_cls]]
            if built_vals and other_vals:
                sdi = compute_sdi(built_vals, other_vals)
                bd = compute_bhattacharyya(built_vals, other_vals)
                jm_2 = compute_jeffries_matusita(bd, sqrt_scale=False)
                jm_sqrt = compute_jeffries_matusita(bd, sqrt_scale=True)
            else:
                sdi = bd = jm_2 = jm_sqrt = None
            sep_for_idx[other_cls] = {
                "sdi": sdi,
                "bd": bd,
                "jd": jm_2,
                "jd_sqrt": jm_sqrt,
            }
        separability[display_name] = sep_for_idx

        y_pred = [pred_fn(r) for r in enriched]
        accuracy[display_name] = compute_confusion_metrics(y_true, y_pred)

    # Correlation matrix across all extracted points
    correlation = {}
    for name_a, key_a, _ in index_defs:
        correlation[name_a] = {}
        vals_a = [r[key_a] for r in enriched]
        for name_b, key_b, _ in index_defs:
            vals_b = [r[key_b] for r in enriched]
            correlation[name_a][name_b] = 1.0 if name_a == name_b else compute_pearson_r(vals_a, vals_b)

    # Mean spectral signature per class (Paper Fig. 2a)
    spectral_profiles = {}
    bands = ["B2", "B3", "B4", "B8", "B11", "B12"]
    for cls in classes:
        rows = by_class[cls]
        if not rows:
            continue
        spectral_profiles[cls] = {
            band: round(mean(r[band] for r in rows if band in r), 4)
            for band in bands
            if any(band in r for r in rows)
        }

    # k = Blue / SWIR1 calibration recommendation (Paper Fig. 2b + scripts/calibrate_k.py)
    built_ks = [r["k"] for r in built_rows]
    bare_ks = [r["k"] for r in by_class["bare_soil"]]
    suggested_k_min = k_min
    k_separable = None
    if built_ks and bare_ks:
        lo_built = min(built_ks)
        hi_bare = max(bare_ks)
        k_separable = lo_built > hi_bare
        suggested_k_min = round((lo_built + hi_bare) / 2, 3) if k_separable else round(max(0.25, lo_built - 0.02), 3)

    scatter = [
        {
            "label": r["label"],
            "name": r.get("name"),
            "lon": r["lon"],
            "lat": r["lat"],
            "blue": round(r["B2"], 4),
            "swir1": round(r["B11"], 4),
            "k": r["k"],
            "amcbi_star": r["amcbi_star"],
            "amcbi": r["amcbi"],
            "classified_built_up": r["amcbi"] > 0,
        }
        for r in enriched
    ]

    return {
        "sample_counts": {c: len(by_class[c]) for c in classes},
        "total_samples": len(enriched),
        "separability": separability,
        "accuracy": accuracy,
        "correlation": correlation,
        "spectral_profiles": spectral_profiles,
        "calibration": {
            "active_k_min": k_min,
            "active_k_max": k_max,
            "suggested_k_min": suggested_k_min,
            "built_up_k_min": round(min(built_ks), 4) if built_ks else None,
            "built_up_k_mean": round(mean(built_ks), 4) if built_ks else None,
            "bare_soil_k_max": round(max(bare_ks), 4) if bare_ks else None,
            "separable": k_separable,
        },
        "scatter": scatter,
    }


def run_accuracy_assessment(
    aoi_geojson: dict,
    year: int,
    samples: list[dict],
    cloud_threshold: int = 20,
    season: SeasonId = "dry_post_monsoon",
    cloud_mask_mode: CloudMaskMode = "scl",
    k_min: float = amcbi_service.K_MIN,
    k_max: float = amcbi_service.K_MAX,
) -> dict:
    """Sample Sentinel-2 L2A imagery at reference points and evaluate AMCBI vs NDBI/NBI/BAEI."""
    require_earth_engine()
    aoi = ee.Geometry(aoi_geojson)
    start, end = season_window(year, season)
    composite = build_composite(
        aoi,
        start,
        end,
        cloud_threshold,
        f"{year} {season}",
        cloud_mask_mode=cloud_mask_mode,
        bands=FULL_SPECTRAL_BANDS,
    )

    # Batch extract all sample geometries in ONE Earth Engine FeatureCollection call.
    features = [
        ee.Feature(
            ee.Geometry.Point([s["lon"], s["lat"]]).buffer(SAMPLE_BUFFER_M),
            {"idx": idx, "label": s["label"], "name": s.get("name") or f"Sample {idx + 1}"},
        )
        for idx, s in enumerate(samples)
    ]
    fc = ee.FeatureCollection(features)
    sampled = composite.reduceRegions(
        collection=fc,
        reducer=ee.Reducer.mean(),
        scale=SAMPLE_SCALE,
        tileScale=4,
    ).getInfo()

    extracted = []
    for feat in sampled.get("features", []):
        props = feat.get("properties", {})
        idx = props.get("idx")
        if idx is None or props.get("B2") is None or props.get("B11") is None:
            continue
        orig = samples[idx]
        extracted.append(
            {
                "lon": orig["lon"],
                "lat": orig["lat"],
                "label": orig["label"],
                "name": orig.get("name"),
                "B2": float(props["B2"]),
                "B3": float(props["B3"]),
                "B4": float(props["B4"]),
                "B8": float(props["B8"]),
                "B11": float(props["B11"]),
                "B12": float(props.get("B12") or 0.0),
            }
        )

    result = evaluate_samples_pure(extracted, k_min=k_min, k_max=k_max)
    result["year"] = year
    result["period"] = {"year": year, "start": start, "end": end}
    result["season"] = season
    return result
