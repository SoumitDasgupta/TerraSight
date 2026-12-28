"""Deterministic, transparent multi-criteria location scoring engine.

Core honesty principles (per TerraSight execution plan):
- Never treat unknown, stale, or unavailable data as positive, safe, or low-risk.
- Report **evidence coverage %** and **unknown factor count** separately from the score.
- Every factor returns its raw score (0..100 or None), normalized weight, weighted
  contribution, data status badge, source, timestamp, evidence string, limitations,
  and plain-language rationale.
- No AI/LLM ever alters score calculations.
"""

from __future__ import annotations

from typing import Any

from app import db
from app.services import benchmarks, providers

DIMENSION_LABELS = {
    "daily_amenities": "Daily amenities",
    "connectivity": "Connectivity",
    "urban_context": "Urban context & change",
    "environmental_screening": "Environmental screening",
    "affordability_fit": "Affordability & user fit",
}

# Approximate reference point for Upper Lake (Bhoj Wetland) shoreline center in Bhopal
# Used ONLY for screening-level pilot proximity checks when property lies inside Bhoj AOI.
_BHOJ_LAKE_REFS = (
    (23.2555, 77.3620),  # Upper Lake west-central
    (23.2595, 77.3835),  # Upper Lake eastern promenade (VIP Road)
    (23.2495, 77.3435),  # Upper Lake west arm
    (23.2355, 77.4055),  # Lower Lake
)
_BHOJ_BOUNDS = (23.17, 23.33, 77.21, 77.49)  # lat_min, lat_max, lon_min, lon_max


def _clamp(val: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, val))


def _dist_to_score(distance_m: float | None, ideal_m: float, far_m: float) -> float | None:
    if distance_m is None:
        return None
    if distance_m <= ideal_m:
        return 100.0
    if distance_m >= far_m:
        return 10.0
    frac = (distance_m - ideal_m) / max(1.0, far_m - ideal_m)
    return round(_clamp(100.0 - frac * 90.0), 1)


def _in_bhoj_pilot(lat: float, lon: float) -> bool:
    return (
        _BHOJ_BOUNDS[0] <= lat <= _BHOJ_BOUNDS[1]
        and _BHOJ_BOUNDS[2] <= lon <= _BHOJ_BOUNDS[3]
    )


def _estimate_bhoj_lake_distance_m(lat: float, lon: float) -> float | None:
    if not _in_bhoj_pilot(lat, lon):
        return None
    return round(min(providers.haversine_m(lat, lon, rlat, rlon) for rlat, rlon in _BHOJ_LAKE_REFS))


def _normalize_weights(raw: dict[str, float]) -> dict[str, float]:
    keys = list(DIMENSION_LABELS.keys())
    cleaned = {k: max(0.0, float(raw.get(k, 0.0))) for k in keys}
    total = sum(cleaned.values())
    if total <= 0:
        return {k: 20.0 for k in keys}
    return {k: round((cleaned[k] / total) * 100.0, 2) for k in keys}


def _score_daily_amenities(poi_data: dict[str, Any] | None) -> dict[str, Any]:
    if not poi_data or poi_data.get("status") == "unavailable":
        return {
            "id": "daily_amenities",
            "label": DIMENSION_LABELS["daily_amenities"],
            "score": None,
            "status": "unavailable",
            "evidence": "Neighborhood POI data unavailable (Overpass unreachable or not queried).",
            "source": "OpenStreetMap Overpass API",
            "timestamp": poi_data.get("fetched_at") if poi_data else None,
            "limitations": "Missing POI data is kept 'unknown' and never scored positively.",
            "rationale": "Run live POI lookup when online to score nearby schools, hospitals, shops and parks.",
        }

    summary = poi_data.get("summary") or {}
    components = [
        ("school", summary.get("school", {}).get("nearest_m"), 400, 3000),
        ("hospital", summary.get("hospital", {}).get("nearest_m"), 500, 3500),
        ("shop", summary.get("shop", {}).get("nearest_m"), 250, 2500),
        ("park", summary.get("park", {}).get("nearest_m"), 300, 2500),
    ]
    sub_scores = []
    evidence_parts = []
    for cat, dist, ideal, far in components:
        s = _dist_to_score(dist, ideal, far)
        if s is not None:
            sub_scores.append(s)
            evidence_parts.append(f"{cat}: {int(dist)} m")
        else:
            evidence_parts.append(f"{cat}: none mapped within {poi_data.get('radius_m', 2000)} m")

    if not sub_scores:
        return {
            "id": "daily_amenities",
            "label": DIMENSION_LABELS["daily_amenities"],
            "score": None,
            "status": "unavailable",
            "evidence": "; ".join(evidence_parts),
            "source": poi_data.get("provider", "OpenStreetMap Overpass API"),
            "timestamp": poi_data.get("fetched_at"),
            "limitations": "No mapped everyday amenities found inside search radius; coverage may be incomplete.",
            "rationale": "Could not verify daily amenities from OpenStreetMap.",
        }

    score = round(sum(sub_scores) / len(sub_scores), 1)
    return {
        "id": "daily_amenities",
        "label": DIMENSION_LABELS["daily_amenities"],
        "score": score,
        "status": poi_data.get("status", "cached"),
        "evidence": " · ".join(evidence_parts),
        "source": poi_data.get("provider", "OpenStreetMap Overpass API"),
        "timestamp": poi_data.get("fetched_at"),
        "limitations": poi_data.get("limitations", "Straight-line distances; OSM coverage may be incomplete."),
        "rationale": (
            f"Based on {len(sub_scores)}/4 mapped amenity categories within {poi_data.get('radius_m', 2000)} m "
            "(straight-line distance)."
        ),
    }


def _score_connectivity(poi_data: dict[str, Any] | None) -> dict[str, Any]:
    if not poi_data or poi_data.get("status") == "unavailable":
        return {
            "id": "connectivity",
            "label": DIMENSION_LABELS["connectivity"],
            "score": None,
            "status": "unavailable",
            "evidence": "Transit/road proximity unavailable (routing ETA provider not configured in MVP).",
            "source": "OpenStreetMap Overpass API",
            "timestamp": poi_data.get("fetched_at") if poi_data else None,
            "limitations": "Distance vs travel time: no real-time traffic or routing ETA claimed.",
            "rationale": "Transit and road access remain unknown until POI data is retrieved.",
        }

    summary = poi_data.get("summary") or {}
    t_dist = summary.get("transit", {}).get("nearest_m")
    r_dist = summary.get("road", {}).get("nearest_m")
    parts = []
    scores = []
    if t_dist is not None:
        scores.append(_dist_to_score(t_dist, 300, 2500))
        parts.append(f"transit stop: {int(t_dist)} m")
    if r_dist is not None:
        scores.append(_dist_to_score(r_dist, 150, 1800))
        parts.append(f"major road: {int(r_dist)} m")

    if not scores:
        return {
            "id": "connectivity",
            "label": DIMENSION_LABELS["connectivity"],
            "score": None,
            "status": "unavailable",
            "evidence": "No mapped transit stops or major roads inside search radius.",
            "source": poi_data.get("provider", "OpenStreetMap Overpass API"),
            "timestamp": poi_data.get("fetched_at"),
            "limitations": "Straight-line proximity only; no commute time/ETA available.",
            "rationale": "Insufficient transit/road evidence in OSM to score connectivity.",
        }

    return {
        "id": "connectivity",
        "label": DIMENSION_LABELS["connectivity"],
        "score": round(sum(scores) / len(scores), 1),
        "status": poi_data.get("status", "cached"),
        "evidence": " · ".join(parts) + " (straight-line, not ETA)",
        "source": poi_data.get("provider", "OpenStreetMap Overpass API"),
        "timestamp": poi_data.get("fetched_at"),
        "limitations": "Distance proxy only — real travel time/ETA requires a configured routing provider.",
        "rationale": "Reflects proximity to mapped public transit and arterial roads.",
    }


def _score_urban_context(lat: float, lon: float) -> dict[str, Any]:
    if not _in_bhoj_pilot(lat, lon):
        return {
            "id": "urban_context",
            "label": DIMENSION_LABELS["urban_context"],
            "score": None,
            "status": "unavailable",
            "evidence": "Outside validated Bhoj Wetland benchmark AOI. Run live GIS Lab analysis for this site.",
            "source": "Sentinel-2 L2A / TerraSight AMCBI",
            "timestamp": None,
            "limitations": "No precomputed urban-change data outside pilot boundary.",
            "rationale": "Use GIS Lab with GEE credentials to generate Sentinel-2 change context here.",
        }

    lake_dist = _estimate_bhoj_lake_distance_m(lat, lon) or 0
    bench = benchmarks.get_validated_bhoj_benchmark()
    zones = bench.get("wetland", {}).get("zones", [])
    if lake_dist < 500:
        zone_idx, growth_pct, zone_label = 0, -2.0, "0–500 m shoreline belt"
        score = 46.0
    elif lake_dist < 1000:
        zone_idx, growth_pct, zone_label = 1, 7.0, "500–1000 m buffer belt"
        score = 62.0
    elif lake_dist < 2000:
        zone_idx, growth_pct, zone_label = 2, 11.6, "1000–2000 m transition belt"
        score = 72.0
    else:
        zone_idx, growth_pct, zone_label = 3, 17.4, "beyond 2000 m urban belt"
        score = 80.0

    if zone_idx < len(zones) and zones[zone_idx].get("growth_pct") is not None:
        growth_pct = zones[zone_idx]["growth_pct"]

    return {
        "id": "urban_context",
        "label": DIMENSION_LABELS["urban_context"],
        "score": score,
        "status": "modeled",
        "evidence": f"{zone_label} · regional 2017→2024 built-up change: {growth_pct:+.1f}% (normalized upper bound)",
        "source": "TerraSight Sentinel-2 L2A AMCBI Benchmark (2017–2024 dry seasons)",
        "timestamp": "2017–2024 dry seasons (Nov–Feb)",
        "limitations": (
            "Regional screening signal (±10 percentage points uncertainty). "
            "NOT a claim that this specific parcel appreciated, was built, or is legally developable."
        ),
        "rationale": (
            f"Wider {zone_label} showed {growth_pct:+.1f}% modeled built-up change between 2017 and 2024."
        ),
    }


def _score_environmental_screening(lat: float, lon: float) -> dict[str, Any]:
    lake_dist = _estimate_bhoj_lake_distance_m(lat, lon)
    if lake_dist is None:
        return {
            "id": "environmental_screening",
            "label": DIMENSION_LABELS["environmental_screening"],
            "score": None,
            "status": "unavailable",
            "evidence": "Outside Bhoj Wetland screening boundary; no flood/wetland layer loaded.",
            "source": "TerraSight Environmental Screening",
            "timestamp": None,
            "limitations": "Unknown environmental status must NEVER be interpreted as low-risk or cleared.",
            "rationale": "Run GIS Lab wetland screening or verify with official environmental records.",
        }

    if lake_dist < 500:
        score = 35.0
        flag = "High screening attention: near Upper/Lower Lake shoreline belt (<500 m)"
        limitation = "Screening layer only — verify statutory FTL / Ramsar setback rules and drainage survey."
    elif lake_dist < 1000:
        score = 58.0
        flag = "Moderate screening attention: 500–1000 m from major lake reference"
        limitation = "Screening layer only — confirm official wetland buffer and flood-zone status."
    elif lake_dist < 2000:
        score = 74.0
        flag = "Lower proximity flag: 1000–2000 m from major lake reference"
        limitation = "Screening layer only — local nallahs/low-lying terrain require site inspection."
    else:
        score = 84.0
        flag = f"Outer belt (~{(lake_dist / 1000):.1f} km from major lake reference)"
        limitation = "Screening-level indicator — NOT a flood-insurance, soil, or environmental clearance."

    return {
        "id": "environmental_screening",
        "label": DIMENSION_LABELS["environmental_screening"],
        "score": score,
        "status": "modeled",
        "evidence": f"{flag} (~{int(lake_dist)} m)",
        "source": "TerraSight Bhoj Wetland Distance-Ring Screening (MNDWI / Sentinel-2)",
        "timestamp": "2017–2024 dry seasons",
        "limitations": limitation,
        "rationale": "Proximity to protected/low-lying water body increases due-diligence requirement.",
    }


def _score_affordability_fit(
    price: float | None,
    area_sqft: float | None,
    target_budget: float | None,
    target_area_sqft: float | None,
    data_source: str,
) -> dict[str, Any]:
    if price is None and area_sqft is None:
        return {
            "id": "affordability_fit",
            "label": DIMENSION_LABELS["affordability_fit"],
            "score": None,
            "status": "unavailable",
            "evidence": "No price or area entered by user.",
            "source": "User-entered property facts",
            "timestamp": None,
            "limitations": "No automated valuation or market price prediction is performed.",
            "rationale": "Add price and size to evaluate affordability fit against your budget.",
        }

    parts = []
    sub_scores = []
    if price is not None:
        parts.append(f"Price: {price:,.0f}")
    if area_sqft is not None:
        parts.append(f"Area: {area_sqft:,.0f} sq ft")
    if price is not None and area_sqft and area_sqft > 0:
        parts.append(f"{(price / area_sqft):,.0f}/sq ft")

    if target_budget is not None and target_budget > 0 and price is not None:
        ratio = price / target_budget
        if ratio <= 0.9:
            sub_scores.append(95.0)
        elif ratio <= 1.0:
            sub_scores.append(85.0)
        elif ratio <= 1.15:
            sub_scores.append(62.0)
        elif ratio <= 1.35:
            sub_scores.append(38.0)
        else:
            sub_scores.append(18.0)
        parts.append(f"vs budget ({target_budget:,.0f}): {ratio * 100:.0f}%")

    if target_area_sqft is not None and target_area_sqft > 0 and area_sqft is not None:
        ratio = area_sqft / target_area_sqft
        if 0.9 <= ratio <= 1.25:
            sub_scores.append(92.0)
        elif ratio >= 0.75:
            sub_scores.append(72.0)
        else:
            sub_scores.append(45.0)

    if not sub_scores:
        # Property facts exist, but user has not set target budget/size yet → neutral honest unknown fit
        return {
            "id": "affordability_fit",
            "label": DIMENSION_LABELS["affordability_fit"],
            "score": None,
            "status": "demo" if data_source == "demo" else "user_entered",
            "evidence": " · ".join(parts) + " (set target budget to score fit)",
            "source": "Demo sample listing" if data_source == "demo" else "User-entered property facts",
            "timestamp": db.utc_now_iso(),
            "limitations": "Price is user-supplied or demo data — not a verified market valuation.",
            "rationale": "Cannot score budget fit until a target budget or area is provided.",
        }

    return {
        "id": "affordability_fit",
        "label": DIMENSION_LABELS["affordability_fit"],
        "score": round(sum(sub_scores) / len(sub_scores), 1),
        "status": "demo" if data_source == "demo" else "user_entered",
        "evidence": " · ".join(parts),
        "source": "Demo sample listing" if data_source == "demo" else "User-entered property facts",
        "timestamp": db.utc_now_iso(),
        "limitations": "Reflects fit against your entered target budget only — NOT an automated valuation.",
        "rationale": "Compares listed/entered price and area directly against your target criteria.",
    }


def compute_location_score(
    *,
    lat: float,
    lon: float,
    price: float | None = None,
    area_sqft: float | None = None,
    data_source: str = "user_entered",
    profile_id: str = "family_living",
    custom_weights: dict[str, float] | None = None,
    target_budget: float | None = None,
    target_area_sqft: float | None = None,
    poi_data: dict[str, Any] | None = None,
    property_name: str = "Selected location",
) -> dict[str, Any]:
    """Compute explainable weighted suitability score & separate coverage metric."""
    profile = db.get_profile(profile_id) or db.get_profile("family_living")
    raw_weights = custom_weights if custom_weights else (profile["weights"] if profile else {})
    weights = _normalize_weights(raw_weights)

    raw_factors = [
        _score_daily_amenities(poi_data),
        _score_connectivity(poi_data),
        _score_urban_context(lat, lon),
        _score_environmental_screening(lat, lon),
        _score_affordability_fit(price, area_sqft, target_budget, target_area_sqft, data_source),
    ]

    known_weight = sum(weights[f["id"]] for f in raw_factors if f["score"] is not None)
    unknown_count = sum(1 for f in raw_factors if f["score"] is None)
    coverage_pct = round(known_weight, 1)

    factors_out: list[dict[str, Any]] = []
    weighted_sum = 0.0
    for f in raw_factors:
        w = weights[f["id"]]
        if f["score"] is not None and known_weight > 0:
            contribution = round((f["score"] * w) / known_weight, 1)
            weighted_sum += contribution
        else:
            contribution = None
        factors_out.append({**f, "weight_pct": w, "contribution": contribution})

    overall_score = round(_clamp(weighted_sum), 1) if known_weight > 0 else None

    # Build plain-language explanation mirroring the execution plan's honest narrative style
    scored_sorted = sorted(
        [f for f in factors_out if f["score"] is not None],
        key=lambda x: x["score"],
        reverse=True,
    )
    strengths = [f["label"].lower() for f in scored_sorted[:2] if f["score"] >= 65]
    cautions = [f["label"].lower() for f in scored_sorted if f["score"] < 60]
    unknowns = [f["label"].lower() for f in factors_out if f["score"] is None]

    parts = []
    if overall_score is not None:
        parts.append(
            f"{property_name} scores {overall_score:.0f}/100 under the {profile['name'] if profile else profile_id} profile "
            f"(evidence coverage {coverage_pct:.0f}%, {unknown_count} factor{'s' if unknown_count != 1 else ''} unknown)."
        )
    else:
        parts.append(
            f"{property_name} cannot be scored yet because all weighted evidence factors are currently unknown."
        )
    if strengths:
        parts.append(f"Relative strengths: {', '.join(strengths)}.")
    if cautions:
        parts.append(f"Warrants further checking: {', '.join(cautions)}.")
    if unknowns:
        parts.append(f"Unavailable / not scored positively: {', '.join(unknowns)}.")
    parts.append(
        "This is a preliminary location comparison, not a property valuation, legal title check, or due-diligence certificate."
    )

    return {
        "property_name": property_name,
        "profile_id": profile["id"] if profile else profile_id,
        "profile_name": profile["name"] if profile else profile_id,
        "overall_score": overall_score,
        "coverage_pct": coverage_pct,
        "unknown_count": unknown_count,
        "total_factors": len(factors_out),
        "weights": weights,
        "factors": factors_out,
        "summary": " ".join(parts),
        "computed_at": db.utc_now_iso(),
        "disclaimer": (
            "Scores are deterministic prioritization aids based on available evidence. "
            "Unknown data reduces coverage and is never scored as safe, good, or low-risk."
        ),
    }


def compare_properties(
    properties: list[dict[str, Any]],
    *,
    profile_id: str = "family_living",
    custom_weights: dict[str, float] | None = None,
    target_budget: float | None = None,
    target_area_sqft: float | None = None,
    fetch_live_pois: bool = False,
) -> dict[str, Any]:
    """Compare 2+ properties side-by-side highlighting trade-offs, not a guaranteed winner."""
    entries = []
    for prop in properties:
        cache_key = f"pois:overpass:{round(prop['lat'], 3)}:{round(prop['lon'], 3)}:2000"
        cached = db.get_cached_evidence(cache_key)
        if cached:
            poi_data = dict(cached["payload"])
            poi_data["status"] = "cached"
            poi_data["fetched_at"] = cached["fetched_at"]
        elif fetch_live_pois:
            poi_data = providers.fetch_nearby_pois(prop["lat"], prop["lon"], allow_remote=True)
        else:
            poi_data = None

        score_result = compute_location_score(
            lat=prop["lat"],
            lon=prop["lon"],
            price=prop.get("price"),
            area_sqft=prop.get("area_sqft"),
            data_source=prop.get("data_source", "user_entered"),
            profile_id=profile_id,
            custom_weights=custom_weights,
            target_budget=target_budget,
            target_area_sqft=target_area_sqft,
            poi_data=poi_data,
            property_name=prop["name"],
        )
        entries.append({"property": prop, "score": score_result})

    # Identify trade-offs per dimension rather than declaring a single blind winner
    tradeoffs: list[str] = []
    for dim_id, dim_label in DIMENSION_LABELS.items():
        candidates = []
        for entry in entries:
            f = next((x for x in entry["score"]["factors"] if x["id"] == dim_id), None)
            if f and f["score"] is not None:
                candidates.append((f["score"], entry["property"]["name"]))
        if len(candidates) >= 2:
            candidates.sort(key=lambda x: x[0], reverse=True)
            best_s, best_n = candidates[0]
            low_s, low_n = candidates[-1]
            if best_s - low_s >= 5:
                tradeoffs.append(f"{dim_label}: {best_n} ({best_s:.0f}) leads {low_n} ({low_s:.0f}).")

    if not tradeoffs:
        tradeoffs.append(
            "Load nearby POI data or set a target budget to reveal fuller trade-offs across all dimensions."
        )

    return {
        "profile_id": profile_id,
        "count": len(entries),
        "items": entries,
        "tradeoffs": tradeoffs,
        "disclaimer": (
            "Side-by-side trade-off view — no single guaranteed 'winner' is declared. "
            "Compare coverage %, unknown factors, and environmental screening notes alongside price."
        ),
        "computed_at": db.utc_now_iso(),
    }
