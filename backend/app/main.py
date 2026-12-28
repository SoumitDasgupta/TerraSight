from contextlib import asynccontextmanager
import logging
import time

import ee
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app import config, db
from app.models.schemas import HealthResponse
from app.routers.change_detection import router as change_detection_router
from app.routers.properties import router as properties_router
from app.services.gee_auth import initialize_earth_engine
from app.services.imagery import SEASON_DEFINITIONS, latest_complete_season_year

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    logger.info("TerraSight SQLite property store initialized.")
    try:
        initialize_earth_engine()
        logger.info("Earth Engine initialized.")
    except Exception as exc:
        logger.error("Earth Engine initialization failed: %s", exc)
        logger.error("See backend/SETUP.md and run: python scripts/verify_gee_auth.py")
    yield


app = FastAPI(
    title="TerraSight · Real Estate Location Intelligence API",
    description=(
        "Evidence-led real estate location intelligence workspace combining property due diligence, "
        "transparent multi-criteria scoring, OpenStreetMap neighborhood context, and Sentinel-2 "
        "AMCBI urban-change & wetland screening workflows."
    ),
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_timing_header(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.1f}"
    return response


app.include_router(change_detection_router)
app.include_router(properties_router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Confirm the API is up and check live Earth Engine connectivity."""
    latest_years = {
        season_id: latest_complete_season_year(season_id)  # type: ignore[arg-type]
        for season_id in SEASON_DEFINITIONS
    }
    try:
        value = ee.Number(1).add(1).getInfo()
        return HealthResponse(
            status="ok",
            earth_engine="connected",
            version="0.3.0",
            latest_years=latest_years,
            detail={"test_computation": value},
        )
    except Exception as exc:
        return HealthResponse(
            status="degraded",
            earth_engine="unavailable",
            version="0.3.0",
            latest_years=latest_years,
            detail=str(exc),
        )
