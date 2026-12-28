"""REST API routes for TerraSight Property Intelligence workspace."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from app import db
from app.models.property_schemas import (
    CompareRequest,
    PropertyCreateRequest,
    PropertyUpdateRequest,
    ScoreRequest,
)
from app.services import providers, scoring

router = APIRouter(prefix="/api", tags=["property-intelligence"])


@router.get("/properties")
def get_properties() -> dict[str, Any]:
    items = db.list_properties()
    return {
        "properties": items,
        "count": len(items),
        "shortlisted_count": sum(1 for p in items if p["shortlisted"]),
    }


@router.post("/properties", status_code=201)
def add_property(request: PropertyCreateRequest) -> dict[str, Any]:
    return db.create_property(request.model_dump())


@router.post("/properties/load-demo")
def load_demo_workspace() -> dict[str, Any]:
    items = db.load_demo_properties()
    return {
        "properties": items,
        "count": len(items),
        "message": "Demo workspace properties loaded (clearly labeled as sample data).",
    }


@router.get("/properties/{property_id}")
def get_single_property(property_id: str) -> dict[str, Any]:
    item = db.get_property(property_id)
    if not item:
        raise HTTPException(status_code=404, detail="Property not found.")
    return item


@router.patch("/properties/{property_id}")
def patch_property(property_id: str, request: PropertyUpdateRequest) -> dict[str, Any]:
    updates = request.model_dump(exclude_unset=True)
    updated = db.update_property(property_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Property not found.")
    return updated


@router.delete("/properties/{property_id}")
def remove_property(property_id: str) -> dict[str, Any]:
    if not db.delete_property(property_id):
        raise HTTPException(status_code=404, detail="Property not found.")
    return {"deleted": True, "id": property_id}


@router.get("/profiles")
def get_profiles() -> dict[str, Any]:
    return {"profiles": db.list_profiles()}


@router.get("/geocode")
def geocode_endpoint(q: str = Query(..., min_length=1, max_length=200)) -> dict[str, Any]:
    return providers.geocode_search(q, allow_remote=True)


@router.get("/pois")
def pois_endpoint(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_m: int = Query(default=2000, ge=300, le=5000),
    refresh: bool = Query(default=False),
) -> dict[str, Any]:
    if refresh:
        return providers.fetch_nearby_pois(lat, lon, radius_m=radius_m, allow_remote=True)
    return providers.fetch_nearby_pois(lat, lon, radius_m=radius_m, allow_remote=True)


@router.post("/score")
def score_endpoint(request: ScoreRequest) -> dict[str, Any]:
    prop = db.get_property(request.property_id) if request.property_id else None
    if request.property_id and not prop:
        raise HTTPException(status_code=404, detail="Property not found.")

    lat = request.lat if request.lat is not None else (prop["lat"] if prop else None)
    lon = request.lon if request.lon is not None else (prop["lon"] if prop else None)
    if lat is None or lon is None:
        raise HTTPException(status_code=400, detail="Provide property_id or both lat and lon.")

    cache_key = f"pois:overpass:{round(lat, 3)}:{round(lon, 3)}:2000"
    cached = db.get_cached_evidence(cache_key)
    if cached:
        poi_data = dict(cached["payload"])
        poi_data["status"] = "cached"
        poi_data["fetched_at"] = cached["fetched_at"]
    elif request.fetch_live_pois:
        poi_data = providers.fetch_nearby_pois(lat, lon, allow_remote=True)
    else:
        poi_data = None

    return scoring.compute_location_score(
        lat=lat,
        lon=lon,
        price=request.price if request.price is not None else (prop["price"] if prop else None),
        area_sqft=request.area_sqft if request.area_sqft is not None else (prop["area_sqft"] if prop else None),
        data_source=prop["data_source"] if prop else "user_entered",
        profile_id=request.profile_id,
        custom_weights=request.custom_weights,
        target_budget=request.target_budget,
        target_area_sqft=request.target_area_sqft,
        poi_data=poi_data,
        property_name=prop["name"] if prop else "Selected location",
    )


@router.post("/compare")
def compare_endpoint(request: CompareRequest) -> dict[str, Any]:
    props = []
    for pid in request.property_ids:
        p = db.get_property(pid)
        if not p:
            raise HTTPException(status_code=404, detail=f"Property '{pid}' not found.")
        props.append(p)
    return scoring.compare_properties(
        props,
        profile_id=request.profile_id,
        custom_weights=request.custom_weights,
        target_budget=request.target_budget,
        target_area_sqft=request.target_area_sqft,
        fetch_live_pois=request.fetch_live_pois,
    )


@router.get("/sources")
def sources_endpoint() -> dict[str, Any]:
    return {"sources": providers.get_data_source_registry()}


@router.get("/integrations")
def integrations_endpoint() -> dict[str, Any]:
    return providers.get_integrations_status()


@router.get("/reports/properties/csv")
def export_properties_csv() -> Response:
    """Export saved properties + honest source labels and disclaimer as CSV."""
    props = db.list_properties()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "name",
            "city",
            "address",
            "lat",
            "lon",
            "property_type",
            "status",
            "data_source",
            "shortlisted",
            "currency",
            "price",
            "area_sqft",
            "price_per_sqft",
            "notes",
            "updated_at",
        ]
    )
    for p in props:
        writer.writerow(
            [
                p["id"],
                p["name"],
                p["city"],
                p["address"],
                p["lat"],
                p["lon"],
                p["property_type"],
                p["status"],
                p["data_source"],
                p["shortlisted"],
                p["currency"],
                p["price"] if p["price"] is not None else "",
                p["area_sqft"] if p["area_sqft"] is not None else "",
                p["price_per_sqft"] if p["price_per_sqft"] is not None else "",
                p["notes"],
                p["updated_at"],
            ]
        )
    writer.writerow([])
    writer.writerow(
        [
            "DISCLAIMER",
            "Exported from TerraSight Property Intelligence. Preliminary location research only — "
            "not a property valuation, legal title check, engineering survey, or environmental clearance.",
        ]
    )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="terrasight_properties_brief.csv"'},
    )
