from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app import config
from app.services.imagery import (
    EARLIEST_ANALYSIS_YEAR,
    CloudMaskMode,
    SeasonId,
    latest_complete_season_year,
)


class Aoi(BaseModel):
    type: Literal["Polygon"]
    coordinates: list[list[list[float]]]

    @model_validator(mode="after")
    def validate_ring(self):
        if not self.coordinates or len(self.coordinates[0]) < 4:
            raise ValueError("AOI polygon must contain an outer ring of at least 4 coordinate pairs.")
        return self


class ResolvedPeriod(BaseModel):
    year: int
    start: str
    end: str


class ChangeDetectionRequest(BaseModel):
    """A comparison of two matched seasonal windows, identified by starting year."""

    aoi: Aoi
    year1: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    year2: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    cloud_threshold: int = Field(default=config.DEFAULT_CLOUD_THRESHOLD, ge=0, le=100)
    include_wetland: bool = True
    season: SeasonId = "dry_post_monsoon"
    cloud_mask_mode: CloudMaskMode = config.DEFAULT_CLOUD_MASK_MODE  # type: ignore[assignment]
    k_min: float = Field(default=config.AMCBI_K_MIN, ge=0.20, le=0.85)
    k_max: float = Field(default=config.AMCBI_K_MAX, ge=0.70, le=1.50)
    confidence_margin: float = Field(default=config.CHANGE_CONFIDENCE_MARGIN, ge=0.0, le=0.08)
    min_pixels: int = Field(default=config.CHANGE_MIN_PIXELS, ge=1, le=100)
    normalize_periods: bool = config.NORMALIZE_PERIODS
    include_index_comparison: bool = False
    include_spectral_layers: bool = False
    eager_export_urls: bool = False

    @model_validator(mode="after")
    def check_params(self):
        latest = latest_complete_season_year(self.season)
        for label, year in (("year1", self.year1), ("year2", self.year2)):
            if year > latest:
                raise ValueError(
                    f"{label}={year} has no completed {self.season} season yet. "
                    f"Most recent available year is {latest}."
                )
        if self.year1 >= self.year2:
            raise ValueError("year1 must be earlier than year2")
        if self.k_min >= self.k_max:
            raise ValueError("k_min must be strictly less than k_max")
        return self


class ChangeStats(BaseModel):
    built_up_km2_period1: float
    built_up_km2_period2: float
    gain_km2: float
    loss_km2: float
    gain_km2_unfiltered: float
    loss_km2_unfiltered: float
    net_change_km2: float
    net_change_pct: float | None
    min_change_unit_m2: float
    change_filtered_pct: float | None
    change_confidence_margin: float
    radiometrically_normalised: bool
    loss_is_error_estimate: bool = True
    k_min: float = config.AMCBI_K_MIN
    k_max: float = config.AMCBI_K_MAX
    min_pixels: int = config.CHANGE_MIN_PIXELS
    season: str = "dry_post_monsoon"
    cloud_mask_mode: str = "scl"
    scene_counts: dict[str, int] = {}
    normalization_coefficients: dict[str, dict[str, float]] = {}


class RingStats(BaseModel):
    index: int
    label: str
    land_km2: float
    built_up_km2_period1: float
    built_up_km2_period2: float
    gain_km2: float
    loss_km2: float
    growth_pct: float | None
    built_up_share_period1_pct: float | None
    built_up_share_period2_pct: float | None


class WaterStats(BaseModel):
    area_km2_period1: float
    area_km2_period2: float
    change_km2: float
    change_pct: float | None


class WetlandAnalysis(BaseModel):
    has_water: bool = True
    rings: list[RingStats]
    water: WaterStats


class IndexComparisonItem(BaseModel):
    index: str
    label: str
    threshold: str
    built_up_km2_period1: float
    built_up_km2_period2: float
    net_change_km2: float
    net_change_pct: float | None
    excess_vs_amcbi_km2: float


class IndexComparisonResult(BaseModel):
    items: list[IndexComparisonItem]
    thresholds: dict[str, Any]


class ChangeDetectionResponse(BaseModel):
    analysis_id: str | None = None
    tiles: dict[str, str]
    export_urls: dict[str, str] = {}
    stats: ChangeStats
    aoi_km2: float
    periods: dict[str, ResolvedPeriod]
    wetland: WetlandAnalysis | None = None
    index_comparison: IndexComparisonResult | None = None
    cached: bool = False


class InspectPointRequest(BaseModel):
    lon: float = Field(..., ge=-180.0, le=180.0)
    lat: float = Field(..., ge=-90.0, le=90.0)
    year1: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    year2: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    aoi: Aoi | None = None
    cloud_threshold: int = Field(default=config.DEFAULT_CLOUD_THRESHOLD, ge=0, le=100)
    season: SeasonId = "dry_post_monsoon"
    cloud_mask_mode: CloudMaskMode = "scl"
    k_min: float = Field(default=config.AMCBI_K_MIN, ge=0.20, le=0.85)
    k_max: float = Field(default=config.AMCBI_K_MAX, ge=0.70, le=1.50)
    confidence_margin: float = Field(default=config.CHANGE_CONFIDENCE_MARGIN, ge=0.0, le=0.08)
    normalize_periods: bool = config.NORMALIZE_PERIODS

    @model_validator(mode="after")
    def check_years(self):
        if self.year1 >= self.year2:
            raise ValueError("year1 must be earlier than year2")
        return self


class TimeseriesRequest(BaseModel):
    aoi: Aoi
    start_year: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    end_year: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    cloud_threshold: int = Field(default=config.DEFAULT_CLOUD_THRESHOLD, ge=0, le=100)
    season: SeasonId = "dry_post_monsoon"
    cloud_mask_mode: CloudMaskMode = "scl"
    k_min: float = Field(default=config.AMCBI_K_MIN, ge=0.20, le=0.85)
    k_max: float = Field(default=config.AMCBI_K_MAX, ge=0.70, le=1.50)
    normalize_periods: bool = config.NORMALIZE_PERIODS
    include_wetland: bool = True

    @model_validator(mode="after")
    def check_range(self):
        latest = latest_complete_season_year(self.season)
        if self.end_year > latest:
            raise ValueError(f"end_year={self.end_year} exceeds latest complete {self.season} year ({latest}).")
        if self.start_year >= self.end_year:
            raise ValueError("start_year must be earlier than end_year")
        return self


class SamplePoint(BaseModel):
    lon: float = Field(..., ge=-180.0, le=180.0)
    lat: float = Field(..., ge=-90.0, le=90.0)
    label: Literal["built_up", "bare_soil", "vegetation", "water"]
    name: str | None = None


class AccuracyAssessmentRequest(BaseModel):
    aoi: Aoi
    year: int = Field(..., ge=EARLIEST_ANALYSIS_YEAR)
    samples: list[SamplePoint] = []
    use_bhopal_reference: bool = False
    cloud_threshold: int = Field(default=config.DEFAULT_CLOUD_THRESHOLD, ge=0, le=100)
    season: SeasonId = "dry_post_monsoon"
    cloud_mask_mode: CloudMaskMode = "scl"
    k_min: float = Field(default=config.AMCBI_K_MIN, ge=0.20, le=0.85)
    k_max: float = Field(default=config.AMCBI_K_MAX, ge=0.70, le=1.50)

    @model_validator(mode="after")
    def check_samples(self):
        latest = latest_complete_season_year(self.season)
        if self.year > latest:
            raise ValueError(f"year={self.year} exceeds latest complete {self.season} year ({latest}).")
        if not self.use_bhopal_reference and len(self.samples) < 2:
            raise ValueError("Provide at least 2 labeled reference points or enable use_bhopal_reference.")
        return self


class ExportJobRequest(BaseModel):
    analysis_id: str | None = None
    export_urls: dict[str, str] | None = None
    format: Literal["shapefile", "geojson", "geotiff"] = "shapefile"


class HealthResponse(BaseModel):
    status: str
    earth_engine: str
    version: str = "0.2.0"
    latest_years: dict[str, int] = {}
    detail: Any = None
