"""Lightweight SQLite persistence for TerraSight Property Intelligence.

Uses Python stdlib sqlite3 so no extra database server or heavy ORM dependency
is required for local MVP deployment. Database path can be overridden with the
``TERRASIGHT_DB_PATH`` environment variable (used by tests for isolation).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from threading import Lock
from typing import Any
import uuid

_DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "terrasight.db"
_DB_LOCK = Lock()


def get_db_path() -> Path:
    configured = os.getenv("TERRASIGHT_DB_PATH", "").strip()
    path = Path(configured) if configured else _DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


DEMO_PROPERTIES: list[dict[str, Any]] = [
    {
        "id": "demo-lakeview-heritage",
        "name": "Lakeview Heritage Residence (Demo)",
        "address": "VIP Road, near Upper Lake Promenade, Bhopal",
        "city": "Bhopal",
        "lat": 23.2578,
        "lon": 77.3865,
        "price": 14500000,
        "currency": "INR",
        "area_sqft": 2400,
        "property_type": "residential",
        "status": "evaluating",
        "data_source": "demo",
        "notes": (
            "Demo candidate near Bhoj Wetland shoreline belt (0-500 m zone). "
            "Verify Full Tank Level (FTL) & statutory wetland setback rules before any decision."
        ),
        "shortlisted": 1,
        "metadata": {
            "demo_label": "Sample demo listing — not a live market offer or verified price",
            "pilot_region": "Bhopal / Bhoj Wetland",
            "bedrooms": 3,
            "road_width_m": 12,
        },
    },
    {
        "id": "demo-arera-family",
        "name": "Arera Colony Family Home (Demo)",
        "address": "E-4 Arera Colony, Bhopal",
        "city": "Bhopal",
        "lat": 23.2145,
        "lon": 77.4342,
        "price": 12800000,
        "currency": "INR",
        "area_sqft": 2150,
        "property_type": "residential",
        "status": "evaluating",
        "data_source": "demo",
        "notes": (
            "Demo candidate in established residential neighborhood (>2000 m from Upper Lake). "
            "Price and specs are illustrative sample values."
        ),
        "shortlisted": 1,
        "metadata": {
            "demo_label": "Sample demo listing — not a live market offer or verified price",
            "pilot_region": "Bhopal / Bhoj Wetland",
            "bedrooms": 3,
            "road_width_m": 10,
        },
    },
    {
        "id": "demo-kolar-plot",
        "name": "Kolar Road Growth Plot (Demo)",
        "address": "Kolar Road Corridor, South Bhopal",
        "city": "Bhopal",
        "lat": 23.1892,
        "lon": 77.4195,
        "price": 7200000,
        "currency": "INR",
        "area_sqft": 2000,
        "property_type": "land",
        "status": "evaluating",
        "data_source": "demo",
        "notes": (
            "Demo land plot in outer expansion corridor. Check urban-change timeline "
            "and confirm title, zoning and drainage independently."
        ),
        "shortlisted": 1,
        "metadata": {
            "demo_label": "Sample demo listing — not a live market offer or verified price",
            "pilot_region": "Bhopal / Bhoj Wetland",
            "bedrooms": None,
            "road_width_m": 18,
        },
    },
    {
        "id": "demo-mp-nagar-mixed",
        "name": "MP Nagar Transit Site (Demo)",
        "address": "Zone II, Maharana Pratap Nagar, Bhopal",
        "city": "Bhopal",
        "lat": 23.2332,
        "lon": 77.4343,
        "price": 18500000,
        "currency": "INR",
        "area_sqft": 1800,
        "property_type": "commercial",
        "status": "watching",
        "data_source": "demo",
        "notes": (
            "Demo mixed-use/commercial site in high-density transit hub. "
            "All pricing and size values are illustrative demo data."
        ),
        "shortlisted": 0,
        "metadata": {
            "demo_label": "Sample demo listing — not a live market offer or verified price",
            "pilot_region": "Bhopal / Bhoj Wetland",
            "bedrooms": None,
            "road_width_m": 24,
        },
    },
]

BUILTIN_PROFILES: list[dict[str, Any]] = [
    {
        "id": "family_living",
        "name": "Family Living",
        "description": "Prioritizes everyday amenities (schools, hospitals, parks) and environmental screening.",
        "weights": {
            "daily_amenities": 32,
            "connectivity": 18,
            "urban_context": 12,
            "environmental_screening": 20,
            "affordability_fit": 18,
        },
    },
    {
        "id": "commute_priority",
        "name": "Commute Priority",
        "description": "Emphasizes transit/road proximity and established urban connectivity.",
        "weights": {
            "daily_amenities": 20,
            "connectivity": 38,
            "urban_context": 15,
            "environmental_screening": 10,
            "affordability_fit": 17,
        },
    },
    {
        "id": "development_site",
        "name": "Development Site",
        "description": "Balances urban-change momentum, road access, affordability fit and screening flags.",
        "weights": {
            "daily_amenities": 12,
            "connectivity": 22,
            "urban_context": 28,
            "environmental_screening": 18,
            "affordability_fit": 20,
        },
    },
    {
        "id": "environment_conscious",
        "name": "Environment-Conscious",
        "description": "Heavily weights water/wetland screening buffers and park access over density.",
        "weights": {
            "daily_amenities": 20,
            "connectivity": 12,
            "urban_context": 13,
            "environmental_screening": 40,
            "affordability_fit": 15,
        },
    },
]


def init_db() -> None:
    """Create schema if missing and seed built-in profiles + demo workspace once."""
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS properties (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    address TEXT NOT NULL DEFAULT '',
                    city TEXT NOT NULL DEFAULT '',
                    lat REAL NOT NULL,
                    lon REAL NOT NULL,
                    price REAL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    area_sqft REAL,
                    property_type TEXT NOT NULL DEFAULT 'residential',
                    status TEXT NOT NULL DEFAULT 'evaluating',
                    data_source TEXT NOT NULL DEFAULT 'user_entered',
                    notes TEXT NOT NULL DEFAULT '',
                    shortlisted INTEGER NOT NULL DEFAULT 0,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS decision_profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    weights_json TEXT NOT NULL,
                    is_builtin INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS evidence_cache (
                    cache_key TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    fetched_at TEXT NOT NULL,
                    expires_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_properties_shortlisted ON properties(shortlisted);
                CREATE INDEX IF NOT EXISTS idx_cache_expires ON evidence_cache(expires_at);
                """
            )
            now = utc_now_iso()
            for profile in BUILTIN_PROFILES:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO decision_profiles
                        (id, name, description, weights_json, is_builtin, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        profile["id"],
                        profile["name"],
                        profile["description"],
                        json.dumps(profile["weights"]),
                        now,
                        now,
                    ),
                )
            count = conn.execute("SELECT COUNT(*) FROM properties").fetchone()[0]
            if count == 0:
                _seed_demo_rows(conn, now)
            conn.commit()
        finally:
            conn.close()


def _seed_demo_rows(conn: sqlite3.Connection, now: str) -> None:
    for prop in DEMO_PROPERTIES:
        conn.execute(
            """
            INSERT OR REPLACE INTO properties (
                id, name, address, city, lat, lon, price, currency, area_sqft,
                property_type, status, data_source, notes, shortlisted,
                metadata_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prop["id"],
                prop["name"],
                prop["address"],
                prop["city"],
                prop["lat"],
                prop["lon"],
                prop["price"],
                prop["currency"],
                prop["area_sqft"],
                prop["property_type"],
                prop["status"],
                prop["data_source"],
                prop["notes"],
                prop["shortlisted"],
                json.dumps(prop["metadata"]),
                now,
                now,
            ),
        )


def _row_to_property(row: sqlite3.Row) -> dict[str, Any]:
    try:
        meta = json.loads(row["metadata_json"] or "{}")
    except json.JSONDecodeError:
        meta = {}
    price = row["price"]
    area = row["area_sqft"]
    price_per_sqft = round(price / area, 2) if (price is not None and area and area > 0) else None
    return {
        "id": row["id"],
        "name": row["name"],
        "address": row["address"],
        "city": row["city"],
        "lat": row["lat"],
        "lon": row["lon"],
        "price": price,
        "currency": row["currency"],
        "area_sqft": area,
        "price_per_sqft": price_per_sqft,
        "property_type": row["property_type"],
        "status": row["status"],
        "data_source": row["data_source"],
        "notes": row["notes"],
        "shortlisted": bool(row["shortlisted"]),
        "metadata": meta,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_properties() -> list[dict[str, Any]]:
    init_db()
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM properties ORDER BY shortlisted DESC, updated_at DESC"
        ).fetchall()
        return [_row_to_property(r) for r in rows]
    finally:
        conn.close()


def get_property(property_id: str) -> dict[str, Any] | None:
    init_db()
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM properties WHERE id = ?", (property_id,)).fetchone()
        return _row_to_property(row) if row else None
    finally:
        conn.close()


def create_property(payload: dict[str, Any]) -> dict[str, Any]:
    init_db()
    prop_id = payload.get("id") or f"prop-{uuid.uuid4().hex[:10]}"
    now = utc_now_iso()
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO properties (
                    id, name, address, city, lat, lon, price, currency, area_sqft,
                    property_type, status, data_source, notes, shortlisted,
                    metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    prop_id,
                    payload["name"],
                    payload.get("address", ""),
                    payload.get("city", ""),
                    float(payload["lat"]),
                    float(payload["lon"]),
                    payload.get("price"),
                    payload.get("currency", "INR"),
                    payload.get("area_sqft"),
                    payload.get("property_type", "residential"),
                    payload.get("status", "evaluating"),
                    payload.get("data_source", "user_entered"),
                    payload.get("notes", ""),
                    1 if payload.get("shortlisted") else 0,
                    json.dumps(payload.get("metadata") or {}),
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM properties WHERE id = ?", (prop_id,)).fetchone()
            return _row_to_property(row)
        finally:
            conn.close()


def update_property(property_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
    init_db()
    allowed = {
        "name",
        "address",
        "city",
        "lat",
        "lon",
        "price",
        "currency",
        "area_sqft",
        "property_type",
        "status",
        "data_source",
        "notes",
        "shortlisted",
        "metadata",
    }
    sets: list[str] = []
    params: list[Any] = []
    for key, value in updates.items():
        if key not in allowed:
            continue
        if key == "metadata":
            sets.append("metadata_json = ?")
            params.append(json.dumps(value or {}))
        elif key == "shortlisted":
            sets.append("shortlisted = ?")
            params.append(1 if value else 0)
        else:
            sets.append(f"{key} = ?")
            params.append(value)

    if not sets:
        return get_property(property_id)

    sets.append("updated_at = ?")
    params.append(utc_now_iso())
    params.append(property_id)

    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                f"UPDATE properties SET {', '.join(sets)} WHERE id = ?",
                params,
            )
            conn.commit()
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM properties WHERE id = ?", (property_id,)).fetchone()
            return _row_to_property(row)
        finally:
            conn.close()


def delete_property(property_id: str) -> bool:
    init_db()
    with _DB_LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM properties WHERE id = ?", (property_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def load_demo_properties() -> list[dict[str, Any]]:
    """Ensure the clearly-labeled demo properties exist without deleting user entries."""
    init_db()
    now = utc_now_iso()
    with _DB_LOCK:
        conn = _connect()
        try:
            _seed_demo_rows(conn, now)
            conn.commit()
        finally:
            conn.close()
    return list_properties()


def list_profiles() -> list[dict[str, Any]]:
    init_db()
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM decision_profiles ORDER BY is_builtin DESC, name ASC"
        ).fetchall()
        out = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "description": r["description"],
                    "weights": json.loads(r["weights_json"]),
                    "is_builtin": bool(r["is_builtin"]),
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
            )
        return out
    finally:
        conn.close()


def get_profile(profile_id: str) -> dict[str, Any] | None:
    for p in list_profiles():
        if p["id"] == profile_id:
            return p
    return None


def get_cached_evidence(cache_key: str) -> dict[str, Any] | None:
    import time

    init_db()
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT payload_json, fetched_at, expires_at FROM evidence_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if not row:
            return None
        if float(row["expires_at"]) < time.time():
            return None
        return {
            "payload": json.loads(row["payload_json"]),
            "fetched_at": row["fetched_at"],
        }
    finally:
        conn.close()


def set_cached_evidence(cache_key: str, provider: str, payload: dict[str, Any], ttl_seconds: int) -> str:
    import time

    init_db()
    fetched_at = utc_now_iso()
    expires_at = time.time() + max(60, ttl_seconds)
    with _DB_LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO evidence_cache
                    (cache_key, provider, payload_json, fetched_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (cache_key, provider, json.dumps(payload), fetched_at, expires_at),
            )
            conn.commit()
        finally:
            conn.close()
    return fetched_at
