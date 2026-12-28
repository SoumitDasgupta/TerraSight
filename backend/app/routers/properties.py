"""REST API routes for TerraSight Property Intelligence workspace."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app import db
from app.models.property_schemas import PropertyCreateRequest, PropertyUpdateRequest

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
