"""Pydantic validation schemas for Property Intelligence endpoints."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

PropertyType = Literal["residential", "land", "commercial", "mixed_use", "other"]
PropertyStatus = Literal["evaluating", "watching", "shortlisted", "rejected", "archived"]
DataSourceType = Literal["user_entered", "demo", "licensed", "public_open"]


class PropertyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    address: str = Field(default="", max_length=260)
    city: str = Field(default="", max_length=80)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    price: float | None = Field(default=None, ge=0.0, le=1e12)
    currency: str = Field(default="INR", min_length=3, max_length=5)
    area_sqft: float | None = Field(default=None, gt=0.0, le=1e9)
    property_type: PropertyType = "residential"
    status: PropertyStatus = "evaluating"
    data_source: DataSourceType = "user_entered"
    notes: str = Field(default="", max_length=2000)
    shortlisted: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name", "address", "city", "notes")
    @classmethod
    def strip_strings(cls, v: str) -> str:
        return v.strip()


class PropertyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    address: str | None = Field(default=None, max_length=260)
    city: str | None = Field(default=None, max_length=80)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    price: float | None = Field(default=None, ge=0.0, le=1e12)
    currency: str | None = Field(default=None, min_length=3, max_length=5)
    area_sqft: float | None = Field(default=None, gt=0.0, le=1e9)
    property_type: PropertyType | None = None
    status: PropertyStatus | None = None
    data_source: DataSourceType | None = None
    notes: str | None = Field(default=None, max_length=2000)
    shortlisted: bool | None = None
    metadata: dict[str, Any] | None = None


class ScoreRequest(BaseModel):
    property_id: str | None = None
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    price: float | None = Field(default=None, ge=0.0)
    area_sqft: float | None = Field(default=None, gt=0.0)
    profile_id: str = "family_living"
    custom_weights: dict[str, float] | None = None
    target_budget: float | None = Field(default=None, ge=0.0)
    target_area_sqft: float | None = Field(default=None, gt=0.0)
    fetch_live_pois: bool = False


class CompareRequest(BaseModel):
    property_ids: list[str] = Field(..., min_length=2, max_length=8)
    profile_id: str = "family_living"
    custom_weights: dict[str, float] | None = None
    target_budget: float | None = Field(default=None, ge=0.0)
    target_area_sqft: float | None = Field(default=None, gt=0.0)
    fetch_live_pois: bool = False
