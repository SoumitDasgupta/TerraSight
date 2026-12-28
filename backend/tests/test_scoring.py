"""Deterministic unit tests for TerraSight's explainable scoring engine."""

from pathlib import Path
import pytest

from app import db
from app.services import scoring


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TERRASIGHT_DB_PATH", str(tmp_path / "test_score.db"))
    db.init_db()
    yield


def test_unknown_data_reduces_coverage_and_is_never_scored_positive():
    # Location outside Bhoj pilot with no POIs and no price/area
    res = scoring.compute_location_score(
        lat=12.97,
        lon=77.59,
        price=None,
        area_sqft=None,
        poi_data=None,
        property_name="Unknown Site",
    )
    assert res["overall_score"] is None
    assert res["coverage_pct"] == 0.0
    assert res["unknown_count"] == 5
    assert all(f["score"] is None for f in res["factors"])
    assert "unknown" in res["summary"].lower()


def test_bhoj_site_scores_screening_and_urban_context_with_honest_coverage():
    res = scoring.compute_location_score(
        lat=23.2578,
        lon=77.3865,
        price=14500000,
        area_sqft=2400,
        target_budget=15000000,
        target_area_sqft=2200,
        data_source="demo",
        poi_data=None,
        property_name="Lakeview Heritage",
    )
    assert res["overall_score"] is not None
    # Daily amenities + connectivity unknown → coverage strictly < 100
    assert res["coverage_pct"] < 100.0
    assert res["unknown_count"] == 2
    env = next(f for f in res["factors"] if f["id"] == "environmental_screening")
    assert env["status"] == "modeled"
    assert env["score"] < 50.0  # near shoreline → higher screening attention


def test_changing_profile_weights_changes_score_deterministically():
    base_kwargs = dict(
        lat=23.2578,
        lon=77.3865,
        price=14500000,
        area_sqft=2400,
        target_budget=15000000,
        data_source="demo",
        poi_data={
            "status": "cached",
            "provider": "OSM Overpass",
            "fetched_at": "2026-12-28T00:00:00Z",
            "radius_m": 2000,
            "summary": {
                "school": {"count": 3, "nearest_m": 450},
                "hospital": {"count": 2, "nearest_m": 600},
                "shop": {"count": 8, "nearest_m": 200},
                "park": {"count": 2, "nearest_m": 300},
                "transit": {"count": 4, "nearest_m": 350},
                "road": {"count": 5, "nearest_m": 120},
            },
        },
    )
    commute = scoring.compute_location_score(profile_id="commute_priority", **base_kwargs)
    env_con = scoring.compute_location_score(profile_id="environment_conscious", **base_kwargs)
    # Shoreline site has strong amenities/transit but low env screening score
    assert commute["overall_score"] > env_con["overall_score"]
    assert commute["coverage_pct"] == 100.0


def test_compare_properties_returns_tradeoffs_not_blind_winner():
    props = db.list_properties()[:3]
    cmp = scoring.compare_properties(props, profile_id="family_living", target_budget=14000000)
    assert cmp["count"] == 3
    assert len(cmp["tradeoffs"]) >= 1
    assert "no single guaranteed 'winner'" in cmp["disclaimer"].lower()
