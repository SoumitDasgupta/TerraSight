from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
import json
from pathlib import Path
from queue import Queue
from tempfile import gettempdir
from threading import Lock, Thread
import time
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from uuid import uuid4
from zipfile import ZipFile

import ee
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel

from app import config
from app.exceptions import AppError, EarthEngineUnavailableError
from app.models.schemas import (
    AccuracyAssessmentRequest,
    ChangeDetectionRequest,
    ChangeDetectionResponse,
    ExportJobRequest,
    InspectPointRequest,
    TimeseriesRequest,
)
from app.services import accuracy, benchmarks, cache, inspector, timeseries
from app.services.change_detection import (
    build_csv_report,
    generate_export_urls_for_spec,
    run_change_detection,
)
from app.services.imagery import SEASON_DEFINITIONS, latest_complete_season_year

router = APIRouter(prefix="/api", tags=["change-detection"])

EARTH_ENGINE_DOWNLOAD_HOST = "earthengine.googleapis.com"
EXPORT_DIR = Path(gettempdir()) / "urban-change-exports"
EXPORT_DIR.mkdir(exist_ok=True)
EXPORT_JOBS: dict[str, dict[str, Any]] = {}
EXPORT_LOCK = Lock()
EXPORT_EXECUTOR = ThreadPoolExecutor(max_workers=2)
LAYER_DOWNLOAD_EXECUTOR = ThreadPoolExecutor(max_workers=5)
LAYER_DOWNLOAD_TIMEOUT_SECONDS = 120


class ShapefileExportRequest(BaseModel):
    export_urls: dict[str, str]


def _cleanup_expired_exports() -> None:
    """Remove expired export jobs and temp ZIP archives to prevent disk/RAM leaks."""
    now = time.time()
    expired_ids: list[str] = []
    with EXPORT_LOCK:
        for job_id, job in EXPORT_JOBS.items():
            if now - job.get("created_at", now) > config.EXPORT_TTL_SECONDS:
                expired_ids.append(job_id)
        for job_id in expired_ids:
            job = EXPORT_JOBS.pop(job_id, None)
            if job and job.get("filename"):
                path = EXPORT_DIR / job["filename"]
                if path.exists():
                    try:
                        path.unlink()
                    except OSError:
                        pass


def _request_to_kwargs(request: ChangeDetectionRequest) -> dict[str, Any]:
    return {
        "aoi_geojson": request.aoi.model_dump(),
        "year1": request.year1,
        "year2": request.year2,
        "cloud_threshold": request.cloud_threshold,
        "include_wetland": request.include_wetland,
        "season": request.season,
        "cloud_mask_mode": request.cloud_mask_mode,
        "k_min": request.k_min,
        "k_max": request.k_max,
        "confidence_margin": request.confidence_margin,
        "min_pixels": request.min_pixels,
        "normalize_periods": request.normalize_periods,
        "include_index_comparison": request.include_index_comparison,
        "include_spectral_layers": request.include_spectral_layers,
        "eager_export_urls": request.eager_export_urls,
    }


def _map_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, EarthEngineUnavailableError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, AppError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, ee.EEException):
        return HTTPException(status_code=502, detail=f"Earth Engine request failed: {exc}")
    return HTTPException(status_code=500, detail=str(exc))


@router.post("/change-detection", response_model=ChangeDetectionResponse)
def change_detection(request: ChangeDetectionRequest) -> ChangeDetectionResponse:
    try:
        result = run_change_detection(**_request_to_kwargs(request))
    except Exception as exc:
        raise _map_exception(exc) from exc
    return ChangeDetectionResponse(**result)


@router.post("/change-detection/stream")
def change_detection_stream(request: ChangeDetectionRequest) -> StreamingResponse:
    """Server-Sent Events stream emitting genuine backend stage telemetry + final payload."""
    queue: Queue[tuple[str, Any]] = Queue()
    kwargs = _request_to_kwargs(request)

    def on_progress(stage: str, message: str, pct: int, telemetry: dict | None = None) -> None:
        queue.put(("progress", {"stage": stage, "message": message, "progress": pct, "telemetry": telemetry or {}}))

    def worker() -> None:
        try:
            result = run_change_detection(**kwargs, progress_cb=on_progress)
            queue.put(("result", ChangeDetectionResponse(**result).model_dump()))
        except Exception as exc:
            http_exc = _map_exception(exc)
            queue.put(("error", {"status_code": http_exc.status_code, "detail": http_exc.detail}))
        finally:
            queue.put(("done", None))

    Thread(target=worker, daemon=True).start()

    def event_stream():
        while True:
            event_type, data = queue.get()
            if event_type == "done":
                break
            yield f"event: {event_type}\ndata: {json.dumps(data)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/timeseries")
def run_timeseries_endpoint(request: TimeseriesRequest) -> dict[str, Any]:
    try:
        return timeseries.run_timeseries(
            aoi_geojson=request.aoi.model_dump(),
            start_year=request.start_year,
            end_year=request.end_year,
            cloud_threshold=request.cloud_threshold,
            season=request.season,
            cloud_mask_mode=request.cloud_mask_mode,
            k_min=request.k_min,
            k_max=request.k_max,
            normalize_periods=request.normalize_periods,
            include_wetland=request.include_wetland,
        )
    except Exception as exc:
        raise _map_exception(exc) from exc


@router.post("/inspect-point")
def inspect_point_endpoint(request: InspectPointRequest) -> dict[str, Any]:
    try:
        return inspector.inspect_point(
            lon=request.lon,
            lat=request.lat,
            year1=request.year1,
            year2=request.year2,
            aoi_geojson=request.aoi.model_dump() if request.aoi else None,
            cloud_threshold=request.cloud_threshold,
            season=request.season,
            cloud_mask_mode=request.cloud_mask_mode,
            k_min=request.k_min,
            k_max=request.k_max,
            confidence_margin=request.confidence_margin,
            normalize_periods=request.normalize_periods,
        )
    except Exception as exc:
        raise _map_exception(exc) from exc


@router.post("/accuracy-assessment")
def accuracy_assessment_endpoint(request: AccuracyAssessmentRequest) -> dict[str, Any]:
    samples = (
        benchmarks.BHOPAL_REFERENCE_SAMPLES
        if request.use_bhopal_reference
        else [s.model_dump() for s in request.samples]
    )
    try:
        return accuracy.run_accuracy_assessment(
            aoi_geojson=request.aoi.model_dump(),
            year=request.year,
            samples=samples,
            cloud_threshold=request.cloud_threshold,
            season=request.season,
            cloud_mask_mode=request.cloud_mask_mode,
            k_min=request.k_min,
            k_max=request.k_max,
        )
    except Exception as exc:
        raise _map_exception(exc) from exc


@router.get("/benchmarks")
def get_benchmarks() -> dict[str, Any]:
    """Return curated study sites, reference sample points, seasons, and validated paper benchmarks."""
    seasons = [
        {
            "id": key,
            "label": meta["label"],
            "description": meta["description"],
            "latest_year": latest_complete_season_year(key),  # type: ignore[arg-type]
        }
        for key, meta in SEASON_DEFINITIONS.items()
    ]
    return {
        "sites": benchmarks.STUDY_SITES,
        "bhopal_reference_samples": benchmarks.BHOPAL_REFERENCE_SAMPLES,
        "seasons": seasons,
        "bhoj_benchmark": benchmarks.get_validated_bhoj_benchmark(),
    }


@router.get("/export-csv/{analysis_id}")
def export_csv(analysis_id: str) -> Response:
    entry = cache.EXPORT_SPEC_CACHE.get(analysis_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Analysis session expired or not found. Re-run analysis first.")
    csv_text = build_csv_report(entry["result"])
    periods = entry["result"].get("periods", {})
    y1 = periods.get("period1", {}).get("year", "p1")
    y2 = periods.get("period2", {}).get("year", "p2")
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="terrasight_report_{y1}_{y2}.csv"'},
    )


def _download_layer(layer_name: str, export_url: str) -> tuple[str, bytes]:
    parsed_url = urlparse(export_url)
    if parsed_url.scheme != "https" or parsed_url.hostname != EARTH_ENGINE_DOWNLOAD_HOST:
        raise ValueError(f"Invalid Earth Engine export URL for {layer_name}")
    request = Request(export_url, headers={"User-Agent": "terrasight/0.3"})
    with urlopen(request, timeout=LAYER_DOWNLOAD_TIMEOUT_SECONDS) as download:
        return layer_name, download.read()


def _fetch_export(
    job_id: str,
    export_urls: dict[str, str] | None,
    analysis_id: str | None = None,
    export_format: str = "shapefile",
) -> None:
    file_path = EXPORT_DIR / f"{job_id}.zip"
    try:
        urls = dict(export_urls or {})
        if not urls and analysis_id:
            entry = cache.EXPORT_SPEC_CACHE.get(analysis_id)
            if not entry:
                raise ValueError("Analysis session expired. Please re-run analysis before exporting.")
            with EXPORT_LOCK:
                EXPORT_JOBS[job_id]["detail"] = f"Generating {export_format.upper()} layers on Earth Engine"
            generated = generate_export_urls_for_spec(entry["spec"], export_format=export_format)
            urls = generated["urls"]

        if not urls:
            raise ValueError("No export layers available.")

        with EXPORT_LOCK:
            EXPORT_JOBS[job_id]["detail"] = f"Downloading {len(urls)} Earth Engine layer(s)"

        downloads = {
            LAYER_DOWNLOAD_EXECUTOR.submit(_download_layer, layer_name, export_url): layer_name
            for layer_name, export_url in urls.items()
        }
        layer_archives: dict[str, bytes] = {}
        for future in as_completed(downloads):
            layer_name, archive = future.result()
            layer_archives[layer_name] = archive
            with EXPORT_LOCK:
                EXPORT_JOBS[job_id]["detail"] = f"Downloaded {len(layer_archives)} of {len(urls)} layers"

        with ZipFile(file_path, "w") as output_zip:
            for layer_name, archive in layer_archives.items():
                if archive[:2] == b"PK":
                    with ZipFile(BytesIO(archive)) as source_zip:
                        for member in source_zip.infolist():
                            if member.is_dir():
                                continue
                            suffix = Path(member.filename).suffix.lower()
                            stem = Path(member.filename).stem
                            if export_format == "geotiff":
                                out_name = member.filename
                            elif export_format == "geojson":
                                out_name = f"{layer_name}{suffix or '.geojson'}"
                            elif suffix in {".shp", ".shx", ".dbf", ".prj", ".cpg"}:
                                out_name = f"{layer_name}{suffix}"
                            else:
                                out_name = f"{layer_name}_{stem}{suffix}"
                            output_zip.writestr(out_name, source_zip.read(member))
                else:
                    ext = ".geojson" if export_format == "geojson" else ".bin"
                    output_zip.writestr(f"{layer_name}{ext}", archive)
    except Exception as exc:
        with EXPORT_LOCK:
            if job_id in EXPORT_JOBS:
                EXPORT_JOBS[job_id]["status"] = "error"
                EXPORT_JOBS[job_id]["detail"] = f"Earth Engine export failed: {exc}"
        return

    with EXPORT_LOCK:
        if job_id in EXPORT_JOBS:
            EXPORT_JOBS[job_id]["status"] = "ready"
            EXPORT_JOBS[job_id]["filename"] = file_path.name
            EXPORT_JOBS[job_id]["format"] = export_format


@router.post("/export")
def start_export(request: ExportJobRequest) -> dict[str, str]:
    """On-demand multi-format export (Shapefile, GeoJSON, or GeoTIFF ZIP)."""
    _cleanup_expired_exports()
    job_id = uuid4().hex
    with EXPORT_LOCK:
        EXPORT_JOBS[job_id] = {
            "status": "preparing",
            "detail": f"Queuing {request.format} export",
            "format": request.format,
            "created_at": time.time(),
        }
    EXPORT_EXECUTOR.submit(
        _fetch_export,
        job_id,
        request.export_urls,
        request.analysis_id,
        request.format,
    )
    return {"job_id": job_id, "status": "preparing"}


@router.get("/export/{job_id}")
def export_status(job_id: str) -> dict[str, Any]:
    with EXPORT_LOCK:
        job = EXPORT_JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Export job not found")
    if job["status"] == "ready":
        return {
            "status": "ready",
            "format": job.get("format", "shapefile"),
            "download_url": f"/api/export/{job_id}/download",
        }
    return {"status": job["status"], "detail": job.get("detail", "")}


@router.get("/export/{job_id}/download")
def download_export(job_id: str) -> FileResponse:
    with EXPORT_LOCK:
        job = EXPORT_JOBS.get(job_id)
    if job is None or job["status"] != "ready":
        raise HTTPException(status_code=404, detail="Export is not ready")
    fmt = job.get("format", "shapefile")
    return FileResponse(
        EXPORT_DIR / job["filename"],
        media_type="application/zip",
        filename=f"terrasight_{fmt}_layers.zip",
    )


# Backward-compatible legacy shapefile routes
@router.post("/export-shapefile")
def start_shapefile_export(request: ShapefileExportRequest) -> dict[str, str]:
    _cleanup_expired_exports()
    job_id = uuid4().hex
    with EXPORT_LOCK:
        EXPORT_JOBS[job_id] = {
            "status": "preparing",
            "format": "shapefile",
            "created_at": time.time(),
        }
    EXPORT_EXECUTOR.submit(_fetch_export, job_id, request.export_urls, None, "shapefile")
    return {"job_id": job_id, "status": "preparing"}


@router.get("/export-shapefile/{job_id}")
def shapefile_export_status(job_id: str) -> dict[str, Any]:
    with EXPORT_LOCK:
        job = EXPORT_JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Export job not found")
    if job["status"] == "ready":
        return {"status": "ready", "download_url": f"/api/export-shapefile/{job_id}/download"}
    return {"status": job["status"], "detail": job.get("detail", "")}


@router.get("/export-shapefile/{job_id}/download")
def download_shapefile_export(job_id: str) -> FileResponse:
    with EXPORT_LOCK:
        job = EXPORT_JOBS.get(job_id)
    if job is None or job["status"] != "ready":
        raise HTTPException(status_code=404, detail="Export is not ready")
    return FileResponse(
        EXPORT_DIR / job["filename"],
        media_type="application/zip",
        filename="urban_change_layers.zip",
    )
