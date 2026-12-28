"""Isolated geospatial provider adapters with caching, attribution & honest degradation.

Design rules:
1. Respect provider usage policies, rate limits and attribution requirements.
2. Cache responses in SQLite (`evidence_cache`) with explicit TTLs.
3. Never fabricate live API responses when a provider fails or is offline.
   Return explicit `status` ("live" | "cached" | "unavailable" | "demo") and
   descriptive limitations instead.
4. Keep credentials optional and never log or return secret values.
"""

from __future__ import annotations

import math
import os
import re
from typing import Any

import httpx

from app import config, db
from app.services import benchmarks

USER_AGENT = "TerraSight/0.3 (real-estate location intelligence; contact: repo owner)"
GEOCODE_TTL_SECONDS = 86400 * 7  # 7 days
POI_TTL_SECONDS = 86400 * 7  # 7 days

_COORD_RE = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$"
)

OVERPASS_ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 points in meters."""
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def parse_coordinates(query: str) -> tuple[float, float] | None:
    """Parse direct 'lat, lon' coordinate strings without calling external geocoders."""
    m = _COORD_RE.match(query or "")
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
        return lat, lon
    return None


def _local_reference_matches(query: str) -> list[dict[str, Any]]:
    q = query.strip().lower()
    matches: list[dict[str, Any]] = []
    for prop in db.list_properties():
        hay = f"{prop['name']} {prop['address']} {prop['city']}".lower()
        if q in hay:
            matches.append(
                {
                    "id": prop["id"],
                    "name": prop["name"],
                    "display_name": f"{prop['name']} — {prop['address'] or prop['city']}",
                    "lat": prop["lat"],
                    "lon": prop["lon"],
                    "bounds": None,
                    "source": prop["data_source"],
                    "type": "saved_property",
                }
            )
    for site in benchmarks.STUDY_SITES:
        hay = f"{site.get('name', '')} {site.get('region', '')}".lower()
        if q in hay:
            coords = site["aoi"]["coordinates"][0]
            lats = [c[1] for c in coords]
            lons = [c[0] for c in coords]
            matches.append(
                {
                    "id": f"site-{site['id']}",
                    "name": site["name"],
                    "display_name": f"{site['name']} ({site.get('region', '')})",
                    "lat": sum(lats) / len(lats),
                    "lon": sum(lons) / len(lons),
                    "bounds": [[min(lats), min(lons)], [max(lats), max(lons)]],
                    "source": "demo",
                    "type": "study_site",
                }
            )
    return matches[:6]


def geocode_search(query: str, *, allow_remote: bool = True) -> dict[str, Any]:
    """Resolve address, place name, or direct 'lat, lon' with graceful fallback."""
    cleaned = (query or "").strip()
    if len(cleaned) < 2:
        return {
            "query": cleaned,
            "status": "unavailable",
            "provider": "none",
            "results": [],
            "ambiguous": False,
            "attribution": "",
            "message": "Enter at least 2 characters or a 'lat, lon' coordinate pair.",
            "fetched_at": db.utc_now_iso(),
        }

    coords = parse_coordinates(cleaned)
    if coords is not None:
        lat, lon = coords
        return {
            "query": cleaned,
            "status": "user_entered",
            "provider": "direct_coordinates",
            "results": [
                {
                    "id": f"coord-{lat:.5f}-{lon:.5f}",
                    "name": f"{lat:.5f}, {lon:.5f}",
                    "display_name": f"Exact coordinates ({lat:.5f}° N, {lon:.5f}° E)",
                    "lat": lat,
                    "lon": lon,
                    "bounds": None,
                    "source": "user_entered",
                    "type": "coordinates",
                }
            ],
            "ambiguous": False,
            "attribution": "User-supplied WGS84 coordinates",
            "message": "Parsed directly as WGS84 coordinates.",
            "fetched_at": db.utc_now_iso(),
        }

    cache_key = f"geocode:nominatim:{cleaned.lower()}"
    cached = db.get_cached_evidence(cache_key)
    if cached:
        payload = dict(cached["payload"])
        payload["status"] = "cached"
        payload["fetched_at"] = cached["fetched_at"]
        return payload

    if allow_remote:
        try:
            with httpx.Client(timeout=6.0, headers={"User-Agent": USER_AGENT}) as client:
                resp = client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={"format": "jsonv2", "limit": 5, "q": cleaned},
                )
            if resp.status_code == 200:
                rows = resp.json()
                results = []
                for item in rows:
                    bbox = item.get("boundingbox")
                    bounds = (
                        [
                            [float(bbox[0]), float(bbox[2])],
                            [float(bbox[1]), float(bbox[3])],
                        ]
                        if isinstance(bbox, list) and len(bbox) == 4
                        else None
                    )
                    results.append(
                        {
                            "id": str(item.get("place_id")),
                            "name": str(item.get("name") or item.get("display_name", "").split(",")[0]),
                            "display_name": str(item.get("display_name", "")),
                            "lat": float(item["lat"]),
                            "lon": float(item["lon"]),
                            "bounds": bounds,
                            "source": "live",
                            "type": str(item.get("type", "place")),
                        }
                    )
                fetched_at = db.utc_now_iso()
                payload = {
                    "query": cleaned,
                    "status": "live",
                    "provider": "OpenStreetMap Nominatim",
                    "results": results,
                    "ambiguous": len(results) > 1,
                    "attribution": "© OpenStreetMap contributors (ODbL)",
                    "message": (
                        "Multiple matching places found — select the exact location."
                        if len(results) > 1
                        else ("Location resolved." if results else "No matches found.")
                    ),
                    "fetched_at": fetched_at,
                }
                db.set_cached_evidence(cache_key, "nominatim", payload, GEOCODE_TTL_SECONDS)
                return payload
        except Exception:
            pass

    local = _local_reference_matches(cleaned)
    return {
        "query": cleaned,
        "status": "demo" if local else "unavailable",
        "provider": "local_reference" if local else "OpenStreetMap Nominatim",
        "results": local,
        "ambiguous": len(local) > 1,
        "attribution": "Saved workspace records & TerraSight study sites",
        "message": (
            "Live geocoder unreachable — showing local saved/study-site matches only."
            if local
            else "Live geocoder unavailable. Enter 'lat, lon' coordinates directly or try again."
        ),
        "fetched_at": db.utc_now_iso(),
    }


def _classify_osm_element(tags: dict[str, Any]) -> str | None:
    amenity = tags.get("amenity", "")
    shop = tags.get("shop", "")
    leisure = tags.get("leisure", "")
    public_transport = tags.get("public_transport", "")
    railway = tags.get("railway", "")
    highway = tags.get("highway", "")

    if amenity in {"school", "college", "university", "kindergarten"}:
        return "school"
    if amenity in {"hospital", "clinic", "pharmacy", "doctors"}:
        return "hospital"
    if (
        amenity in {"bus_station"}
        or public_transport in {"station", "platform", "stop_position"}
        or railway in {"station", "halt", "tram_stop", "subway_entrance"}
        or highway == "bus_stop"
    ):
        return "transit"
    if shop or amenity in {"marketplace", "supermarket", "bank", "atm"}:
        return "shop"
    if leisure in {"park", "garden", "playground", "nature_reserve"}:
        return "park"
    if highway in {"primary", "secondary", "trunk", "motorway"}:
        return "road"
    return None


def fetch_nearby_pois(
    lat: float,
    lon: float,
    *,
    radius_m: int = 2000,
    allow_remote: bool = True,
) -> dict[str, Any]:
    """Fetch nearby everyday amenities via OpenStreetMap Overpass with caching."""
    radius_m = max(300, min(5000, int(radius_m)))
    cache_key = f"pois:overpass:{round(lat, 3)}:{round(lon, 3)}:{radius_m}"
    cached = db.get_cached_evidence(cache_key)
    if cached:
        payload = dict(cached["payload"])
        payload["status"] = "cached"
        payload["fetched_at"] = cached["fetched_at"]
        return payload

    categories = ("school", "hospital", "transit", "shop", "park", "road")

    if allow_remote:
        overpass_query = f"""
[out:json][timeout:12];
(
  node["amenity"~"school|college|university|kindergarten|hospital|clinic|pharmacy|doctors|bus_station|marketplace"](around:{radius_m},{lat},{lon});
  way["amenity"~"school|college|university|hospital|clinic"](around:{radius_m},{lat},{lon});
  node["shop"~"supermarket|convenience|mall|general|bakery"](around:{radius_m},{lat},{lon});
  node["highway"="bus_stop"](around:{radius_m},{lat},{lon});
  node["railway"~"station|halt|tram_stop|subway_entrance"](around:{radius_m},{lat},{lon});
  node["public_transport"~"station|stop_position"](around:{radius_m},{lat},{lon});
  way["leisure"~"park|garden|playground|nature_reserve"](around:{radius_m},{lat},{lon});
  node["leisure"~"park|garden|playground"](around:{radius_m},{lat},{lon});
  way["highway"~"primary|secondary|trunk|motorway"](around:{min(radius_m, 1500)},{lat},{lon});
);
out center 180;
""".strip()
        for endpoint in OVERPASS_ENDPOINTS:
            try:
                with httpx.Client(timeout=12.0, headers={"User-Agent": USER_AGENT}) as client:
                    resp = client.post(endpoint, data={"data": overpass_query})
                if resp.status_code != 200:
                    continue
                data = resp.json()
                elements = data.get("elements", [])
                items: list[dict[str, Any]] = []
                for el in elements:
                    tags = el.get("tags") or {}
                    cat = _classify_osm_element(tags)
                    if not cat:
                        continue
                    el_lat = el.get("lat") if "lat" in el else (el.get("center") or {}).get("lat")
                    el_lon = el.get("lon") if "lon" in el else (el.get("center") or {}).get("lon")
                    if el_lat is None or el_lon is None:
                        continue
                    dist = round(haversine_m(lat, lon, float(el_lat), float(el_lon)))
                    name = (
                        tags.get("name")
                        or tags.get("ref")
                        or f"Unnamed {cat.replace('_', ' ')}"
                    )
                    items.append(
                        {
                            "id": f"osm-{el.get('type', 'node')}-{el.get('id')}",
                            "category": cat,
                            "name": str(name)[:120],
                            "lat": float(el_lat),
                            "lon": float(el_lon),
                            "distance_m": dist,
                            "source": "OpenStreetMap / Overpass",
                            "osm_type": el.get("type", "node"),
                        }
                    )

                items.sort(key=lambda x: x["distance_m"])
                summary: dict[str, dict[str, Any]] = {}
                for cat in categories:
                    group = [i for i in items if i["category"] == cat]
                    summary[cat] = {
                        "count": len(group),
                        "nearest_m": group[0]["distance_m"] if group else None,
                        "nearest_name": group[0]["name"] if group else None,
                    }

                fetched_at = db.utc_now_iso()
                payload = {
                    "lat": lat,
                    "lon": lon,
                    "radius_m": radius_m,
                    "status": "live",
                    "provider": "OpenStreetMap Overpass API",
                    "attribution": "© OpenStreetMap contributors (ODbL)",
                    "fetched_at": fetched_at,
                    "total_found": len(items),
                    "summary": summary,
                    "items": items[:120],
                    "limitations": (
                        "OpenStreetMap coverage varies by neighborhood and may be incomplete. "
                        "Distances are straight-line (haversine) meters — not road routing or travel time/ETA."
                    ),
                }
                db.set_cached_evidence(cache_key, "overpass", payload, POI_TTL_SECONDS)
                return payload
            except Exception:
                continue

    return {
        "lat": lat,
        "lon": lon,
        "radius_m": radius_m,
        "status": "unavailable",
        "provider": "OpenStreetMap Overpass API",
        "attribution": "© OpenStreetMap contributors (ODbL)",
        "fetched_at": db.utc_now_iso(),
        "total_found": 0,
        "summary": {cat: {"count": None, "nearest_m": None, "nearest_name": None} for cat in categories},
        "items": [],
        "limitations": (
            "Live Overpass API is currently unreachable or rate-limited. "
            "No POIs were fabricated; missing amenity data is marked 'unknown' in scoring."
        ),
    }


def get_data_source_registry() -> list[dict[str, Any]]:
    """Transparent registry of every data source, license, status and limitation."""
    gee_configured = bool(config.GEE_PROJECT_ID)
    return [
        {
            "id": "nominatim",
            "name": "OpenStreetMap Nominatim Geocoding",
            "category": "Geocoding & Address Search",
            "status": "live",
            "credentials_required": False,
            "license": "ODbL (Open Database License)",
            "terms_url": "https://operations.osmfoundation.org/policies/nominatim/",
            "attribution": "© OpenStreetMap contributors",
            "refresh": "On demand; cached locally for 7 days",
            "coverage": "Global (quality varies by locality)",
            "limitations": "Strict rate limits; direct lat/lon entry supported as zero-network fallback.",
        },
        {
            "id": "overpass",
            "name": "OpenStreetMap Overpass API",
            "category": "Neighborhood Amenities / POIs",
            "status": "live",
            "credentials_required": False,
            "license": "ODbL (Open Database License)",
            "terms_url": "https://wiki.openstreetmap.org/wiki/Overpass_API",
            "attribution": "© OpenStreetMap contributors",
            "refresh": "On demand; cached locally for 7 days",
            "coverage": "Global (user-contributed)",
            "limitations": "May miss unmapped shops/schools; reports straight-line distance, not commute ETA.",
        },
        {
            "id": "sentinel2_gee",
            "name": "Copernicus Sentinel-2 L2A via Google Earth Engine",
            "category": "Urban Change Timeline & AMCBI",
            "status": "configured" if gee_configured else "unavailable",
            "credentials_required": True,
            "license": "Copernicus Open Access / GEE Terms",
            "terms_url": "https://earthengine.google.com/terms/",
            "attribution": "Copernicus Sentinel-2 · Google Earth Engine · Smitha et al. (2026) AMCBI",
            "refresh": "Completed post-monsoon dry seasons (Nov–Feb, 2017 onwards)",
            "coverage": "10 m optical imagery; validated pilot in Bhoj Wetland / Bhopal",
            "limitations": (
                "Screening-level regional context (±10 percentage points uncertainty). "
                "Does not certify parcel-level appreciation, construction legality, or zoning."
            ),
        },
        {
            "id": "bhoj_wetland_screening",
            "name": "Bhoj Wetland Distance-Ring Screening",
            "category": "Environmental & Resilience Lens",
            "status": "modeled",
            "credentials_required": False,
            "license": "Derived from Sentinel-2 L2A & MNDWI water mask",
            "terms_url": "",
            "attribution": "TerraSight validated Bhoj Wetland benchmark (2017–2024)",
            "refresh": "Validated reference snapshot (2017 vs 2024 dry seasons)",
            "coverage": "Bhoj Wetland / Bhopal pilot boundary",
            "limitations": (
                "Screening layer only — NOT a Full Tank Level (FTL) survey, flood insurance "
                "certificate, wetland boundary ruling, or environmental clearance."
            ),
        },
        {
            "id": "property_workspace",
            "name": "Local Property Workspace (SQLite)",
            "category": "Property Facts & Pricing",
            "status": "user_entered",
            "credentials_required": False,
            "license": "User-supplied / local demo seed",
            "terms_url": "",
            "attribution": "User-entered records & clearly marked demo listings",
            "refresh": "Instant local persistence",
            "coverage": "User-defined properties",
            "limitations": "No automated valuation, live MLS feed, or title verification included in MVP.",
        },
    ]


def get_integrations_status() -> dict[str, Any]:
    """Return startup integration checklist without leaking any secret values."""
    has_gee_project = bool(config.GEE_PROJECT_ID)
    has_sa = bool(config.GEE_SERVICE_ACCOUNT_EMAIL and config.GEE_SERVICE_ACCOUNT_KEY)
    has_routing_key = bool(os.getenv("ROUTING_API_KEY", "").strip())
    return {
        "core_mvp_ready": True,
        "paid_credentials_required": False,
        "integrations": [
            {
                "id": "sqlite_workspace",
                "name": "Local Property Store (SQLite)",
                "configured": True,
                "required_for_mvp": True,
                "env_vars": ["TERRASIGHT_DB_PATH (optional)"],
                "purpose": "Persists properties, shortlists, profiles, and responsible API cache.",
            },
            {
                "id": "osm_nominatim_overpass",
                "name": "OpenStreetMap (Nominatim & Overpass)",
                "configured": True,
                "required_for_mvp": False,
                "env_vars": [],
                "purpose": "Public geocoding and nearby POI evidence (no key required; graceful fallback if offline).",
            },
            {
                "id": "google_earth_engine",
                "name": "Google Earth Engine (Sentinel-2 Live)",
                "configured": has_gee_project,
                "auth_mode": "service_account" if has_sa else ("user_oauth_or_project" if has_gee_project else "unconfigured"),
                "required_for_mvp": False,
                "env_vars": ["GEE_PROJECT_ID", "GEE_SERVICE_ACCOUNT_EMAIL (optional)", "GEE_SERVICE_ACCOUNT_KEY (optional)"],
                "purpose": "Live cloud-computed AMCBI urban-change detection & pixel probes. Validated Bhoj Wetland benchmark works without GEE.",
            },
            {
                "id": "routing_eta",
                "name": "Routing / Commute ETA Provider",
                "configured": has_routing_key,
                "required_for_mvp": False,
                "env_vars": ["ROUTING_API_KEY (optional future adapter)"],
                "purpose": "Optional true travel-time ETAs. In MVP, connectivity uses transparent straight-line distance to transit/roads.",
            },
        ],
    }
