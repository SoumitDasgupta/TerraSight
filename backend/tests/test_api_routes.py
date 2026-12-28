"""FastAPI route & contract tests (using mocked Earth Engine service boundary)."""

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.services import cache

client = TestClient(app)

SAMPLE_AOI = {
    "type": "Polygon",
    "coordinates": [[[77.22, 23.18], [77.48, 23.18], [77.48, 23.32], [77.22, 23.32], [77.22, 23.18]]],
}

MOCK_RESULT = {
    "analysis_id": "test-analysis-123",
    "tiles": {
        "period1_rgb": "https://example.com/p1/{z}/{x}/{y}",
        "period2_rgb": "https://example.com/p2/{z}/{x}/{y}",
        "period1_amcbi": "https://example.com/b1/{z}/{x}/{y}",
        "period2_amcbi": "https://example.com/b2/{z}/{x}/{y}",
        "gain": "https://example.com/gain/{z}/{x}/{y}",
        "loss": "https://example.com/loss/{z}/{x}/{y}",
        "water": "https://example.com/water/{z}/{x}/{y}",
    },
    "export_urls": {},
    "stats": {
        "built_up_km2_period1": 54.85,
        "built_up_km2_period2": 62.45,
        "gain_km2": 6.86,
        "loss_km2": 1.73,
        "gain_km2_unfiltered": 21.45,
        "loss_km2_unfiltered": 13.84,
        "net_change_km2": 7.6,
        "net_change_pct": 13.9,
        "min_change_unit_m2": 1100.0,
        "change_filtered_pct": 75.6,
        "change_confidence_margin": 0.02,
        "radiometrically_normalised": True,
        "loss_is_error_estimate": True,
        "k_min": 0.42,
        "k_max": 1.0,
        "min_pixels": 11,
        "season": "dry_post_monsoon",
        "cloud_mask_mode": "scl",
        "scene_counts": {"period1": 16, "period2": 19},
        "normalization_coefficients": {"B2": {"gain": 1.04, "offset": 0.002}},
    },
    "aoi_km2": 414.2,
    "periods": {
        "period1": {"year": 2017, "start": "2017-11-01", "end": "2018-02-28"},
        "period2": {"year": 2024, "start": "2024-11-01", "end": "2025-02-28"},
    },
    "wetland": None,
    "index_comparison": None,
    "cached": False,
}


def test_health_and_benchmarks_endpoints():
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["version"] == "0.2.0"
    assert "dry_post_monsoon" in body["latest_years"]

    bench = client.get("/api/benchmarks")
    assert bench.status_code == 200
    bdata = bench.json()
    assert len(bdata["sites"]) >= 6
    assert len(bdata["bhopal_reference_samples"]) >= 10
    assert bdata["bhoj_benchmark"]["stats"]["net_change_pct"] == 13.9


def test_change_detection_validation_rejects_bad_params():
    resp = client.post(
        "/api/change-detection",
        json={"aoi": SAMPLE_AOI, "year1": 2024, "year2": 2020},
    )
    assert resp.status_code == 422

    resp_k = client.post(
        "/api/change-detection",
        json={"aoi": SAMPLE_AOI, "year1": 2017, "year2": 2024, "k_min": 0.8, "k_max": 0.75},
    )
    assert resp_k.status_code == 422


def test_change_detection_and_csv_export():
    cache.EXPORT_SPEC_CACHE.clear()
    with patch("app.routers.change_detection.run_change_detection") as mock_run:
        mock_run.return_value = MOCK_RESULT
        resp = client.post(
            "/api/change-detection",
            json={
                "aoi": SAMPLE_AOI,
                "year1": 2017,
                "year2": 2024,
                "cloud_threshold": 20,
                "include_wetland": True,
            },
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["stats"]["net_change_pct"] == 13.9
    assert data["analysis_id"] == "test-analysis-123"

    # Seed export cache and verify CSV download
    cache.EXPORT_SPEC_CACHE.set("test-analysis-123", {"spec": {}, "result": MOCK_RESULT})
    csv_resp = client.get("/api/export-csv/test-analysis-123")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Built-up Period 1,54.85,km2" in csv_resp.text


def test_change_detection_sse_stream():
    def fake_run(**kwargs):
        cb = kwargs.get("progress_cb")
        if cb:
            cb("validate_aoi", "Validating AOI", 10, None)
            cb("complete", "Done", 100, None)
        return MOCK_RESULT

    with patch("app.routers.change_detection.run_change_detection", side_effect=fake_run):
        with client.stream(
            "POST",
            "/api/change-detection/stream",
            json={"aoi": SAMPLE_AOI, "year1": 2017, "year2": 2024},
        ) as resp:
            assert resp.status_code == 200
            raw = "".join(resp.iter_text())
    assert "event: progress" in raw
    assert "event: result" in raw
    payload_line = [line for line in raw.splitlines() if line.startswith("data:")][-1]
    parsed = json.loads(payload_line.replace("data:", "", 1).strip())
    assert parsed["stats"]["net_change_km2"] == 7.6


def test_inspect_timeseries_accuracy_routes():
    with patch("app.routers.change_detection.inspector.inspect_point", return_value={"lon": 77.4, "lat": 23.23, "has_data": True, "transition": "stable_built_up"}):
        r1 = client.post("/api/inspect-point", json={"lon": 77.4, "lat": 23.23, "year1": 2017, "year2": 2024})
        assert r1.status_code == 200
        assert r1.json()["transition"] == "stable_built_up"

    with patch("app.routers.change_detection.timeseries.run_timeseries", return_value={"aoi_km2": 414.2, "series": []}):
        r2 = client.post("/api/timeseries", json={"aoi": SAMPLE_AOI, "start_year": 2017, "end_year": 2024})
        assert r2.status_code == 200
        assert r2.json()["aoi_km2"] == 414.2

    with patch("app.routers.change_detection.accuracy.run_accuracy_assessment", return_value={"total_samples": 16}):
        r3 = client.post(
            "/api/accuracy-assessment",
            json={"aoi": SAMPLE_AOI, "year": 2024, "use_bhopal_reference": True},
        )
        assert r3.status_code == 200
        assert r3.json()["total_samples"] == 16
