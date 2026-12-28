"""Unit tests for TerraSight SQLite property persistence and validation."""

from pathlib import Path
import pytest

from app import db


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_terrasight.db"
    monkeypatch.setenv("TERRASIGHT_DB_PATH", str(db_file))
    db.init_db()
    yield


def test_demo_seed_creates_labeled_properties_and_profiles():
    props = db.list_properties()
    assert len(props) >= 4
    assert all(p["data_source"] == "demo" for p in props)
    assert all("Demo" in p["name"] for p in props)

    profiles = db.list_profiles()
    ids = {p["id"] for p in profiles}
    assert {"family_living", "commute_priority", "development_site", "environment_conscious"}.issubset(ids)


def test_property_crud_lifecycle():
    created = db.create_property(
        {
            "name": "Test Plot Alpha",
            "address": "12 Sample Street",
            "city": "Bhopal",
            "lat": 23.245,
            "lon": 77.412,
            "price": 5000000,
            "area_sqft": 2000,
            "property_type": "land",
            "notes": "Corner plot",
            "shortlisted": True,
        }
    )
    assert created["id"].startswith("prop-")
    assert created["price_per_sqft"] == 2500.0
    assert created["data_source"] == "user_entered"
    assert created["shortlisted"] is True

    fetched = db.get_property(created["id"])
    assert fetched is not None
    assert fetched["name"] == "Test Plot Alpha"

    updated = db.update_property(
        created["id"],
        {"price": 6000000, "shortlisted": False, "notes": "Updated notes"},
    )
    assert updated is not None
    assert updated["price"] == 6000000
    assert updated["price_per_sqft"] == 3000.0
    assert updated["shortlisted"] is False
    assert updated["notes"] == "Updated notes"

    deleted = db.delete_property(created["id"])
    assert deleted is True
    assert db.get_property(created["id"]) is None
    assert db.delete_property(created["id"]) is False


def test_load_demo_preserves_user_properties():
    user_prop = db.create_property(
        {
            "name": "User Home",
            "lat": 23.25,
            "lon": 77.40,
            "data_source": "user_entered",
        }
    )
    db.delete_property("demo-kolar-plot")
    after = db.load_demo_properties()
    ids = {p["id"] for p in after}
    assert user_prop["id"] in ids
    assert "demo-kolar-plot" in ids


def test_properties_http_crud_and_validation():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    bad = client.post("/api/properties", json={"name": "Bad", "lat": 120.0, "lon": 77.4})
    assert bad.status_code == 422

    res = client.post(
        "/api/properties",
        json={
            "name": "API Created Site",
            "city": "Bhopal",
            "lat": 23.22,
            "lon": 77.42,
            "price": 9000000,
            "area_sqft": 1800,
            "property_type": "residential",
        },
    )
    assert res.status_code == 201
    prop_id = res.json()["id"]
    assert res.json()["price_per_sqft"] == 5000.0

    listing = client.get("/api/properties")
    assert listing.status_code == 200
    assert any(p["id"] == prop_id for p in listing.json()["properties"])

    patch = client.patch(f"/api/properties/{prop_id}", json={"shortlisted": True})
    assert patch.status_code == 200
    assert patch.json()["shortlisted"] is True

    delete = client.delete(f"/api/properties/{prop_id}")
    assert delete.status_code == 200
    assert delete.json()["deleted"] is True

    missing = client.get(f"/api/properties/{prop_id}")
    assert missing.status_code == 404

    profiles = client.get("/api/profiles")
    assert profiles.status_code == 200
    assert len(profiles.json()["profiles"]) == 4
