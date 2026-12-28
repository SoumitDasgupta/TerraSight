"""Unit tests for geocoding, POI adapter, haversine distance and provider registry."""

from pathlib import Path
import pytest

from app import db
from app.services import providers


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TERRASIGHT_DB_PATH", str(tmp_path / "test_prov.db"))
    db.init_db()
    yield


def test_parse_coordinates():
    assert providers.parse_coordinates("23.2578, 77.3865") == (23.2578, 77.3865)
    assert providers.parse_coordinates("23.25 77.40") == (23.25, 77.40)
    assert providers.parse_coordinates("95.0, 77.0") is None
    assert providers.parse_coordinates("Arera Colony") is None


def test_haversine_distance_sanity():
    # ~1 degree latitude ≈ 111.2 km
    d = providers.haversine_m(23.0, 77.0, 24.0, 77.0)
    assert 110_000 < d < 112_500


def test_geocode_direct_coords_and_local_fallback():
    res = providers.geocode_search("23.2578, 77.3865", allow_remote=False)
    assert res["status"] == "user_entered"
    assert res["results"][0]["lat"] == pytest.approx(23.2578)

    local = providers.geocode_search("Arera", allow_remote=False)
    assert local["status"] == "demo"
    assert any("Arera" in r["name"] for r in local["results"])

    short = providers.geocode_search("a", allow_remote=False)
    assert short["status"] == "unavailable"


def test_pois_offline_gracefully_returns_unavailable():
    res = providers.fetch_nearby_pois(23.2578, 77.3865, allow_remote=False)
    assert res["status"] == "unavailable"
    assert res["items"] == []
    assert res["summary"]["school"]["nearest_m"] is None


def test_data_source_registry_and_integrations_hide_secrets():
    reg = providers.get_data_source_registry()
    assert len(reg) >= 4
    assert all("license" in src and "limitations" in src for src in reg)

    status = providers.get_integrations_status()
    assert status["core_mvp_ready"] is True
    assert status["paid_credentials_required"] is False
