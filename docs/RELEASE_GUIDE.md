# TerraSight Property Intelligence — Release & Demo Guide

> **Core promise:** *"Know the location beyond the listing."*
> An evidence-led real-estate location intelligence workspace combining transparent neighborhood evidence, explainable multi-criteria scoring, Sentinel-2 urban-change context, environmental screening, and shareable research briefs.

---

## 1. Windows Setup & Run Instructions

### Prerequisites
- Python 3.11+ (tested with Python 3.13.3 in `backend/.venv`)
- Node.js 20+ (tested with Node v24.12.0 / npm 11.6.2)
- **No paid API keys required** for the core MVP (property workspace, demo dataset, scoring, comparison, CSV/PDF brief, validated Bhoj Wetland benchmark).

### Start Backend (PowerShell)
```powershell
cd f:\TerraSight\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```
- Note: Do **not** use `--reload` inside OneDrive-synced folders; restart the process manually after backend edits.
- OpenAPI docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### Start Frontend (PowerShell)
```powershell
cd f:\TerraSight\frontend
npm run dev
```
- App URL: `http://localhost:5173`

### Verification Commands
```powershell
# Backend test suite (82 tests)
cd f:\TerraSight\backend
.\.venv\Scripts\python.exe -m pytest tests/ -q

# Frontend lint & production build
cd f:\TerraSight\frontend
npm run lint
npm run build
```

---

## 2. Optional Credentials & Data Sources

| Integration | Required for MVP? | Env Var(s) | Behavior if Missing |
| --- | --- | --- | --- |
| Local SQLite Property Store | Yes (auto-created) | `TERRASIGHT_DB_PATH` (optional) | Defaults to `backend/data/terrasight.db` with 4 clearly-labeled Bhopal demo listings |
| OpenStreetMap Nominatim | No | None | Direct `lat, lon` parsing + local saved/study-site fallback |
| OpenStreetMap Overpass API | No | None | Returns `unavailable`; missing POIs are marked `unknown` in scoring |
| Google Earth Engine (Sentinel-2) | No | `GEE_PROJECT_ID`, optional SA vars | Validated Bhoj Wetland 2017–2024 benchmark & GIS Lab reference remain accessible |
| Routing / Commute ETA Provider | No (future) | `ROUTING_API_KEY` | Uses straight-line proximity to transit/roads; never fabricates ETA |

---

## 3. Architecture Summary

- **Frontend (`frontend/`)**: React 19 + Vite 8 + Leaflet 1.9.4
  - **Research** (`ResearchWorkspace.jsx`): Map-centric workspace with search, property CRUD modal, POI category toggles, clickable **Location Evidence Cards**, explainable score & weights, urban-change/wetland screening panel, and printable Research Brief.
  - **Compare** (`CompareView.jsx`): Side-by-side 2–6 property trade-off matrix with sticky headers, factor bars, honest unknowns, and print/CSV export.
  - **GIS Lab** (preserved existing workbench): Full Sentinel-2 L2A / AMCBI bi-temporal change detection, Swipe Compare, Spectral Probe, Accuracy Assessment, Timeseries, and Bhoj Wetland distance-ring analysis.
  - **Sources** (`SourcesView.jsx`): Transparent data-source registry, licenses, limitations, and startup integration checklist.
- **Backend (`backend/`)**: FastAPI + Pydantic + SQLite (`app/db.py`)
  - Preserved GIS pipeline: `amcbi.py`, `change_detection.py`, `change_filters.py`, `normalization.py`, `wetland.py`, `timeseries.py`, `inspector.py`, `accuracy.py`, `benchmarks.py`.
  - New services: `services/providers.py` (Nominatim/Overpass adapters + caching + source registry), `services/scoring.py` (deterministic explainable score engine), `routers/properties.py` (CRUD, geocode, POIs, score, compare, CSV export).

---

## 4. 3–4 Minute Hackathon Demo Script

1. **Open Research workspace** — highlight the 4 clearly labeled Bhopal / Bhoj Wetland demo properties (*Lakeview Heritage Residence*, *Arera Colony Family Home*, *Kolar Road Growth Plot*, *MP Nagar Transit Site*).
2. **Inspect Evidence Cards** — click *Lakeview Heritage Residence*. Point out separate **Suitability Score** vs **Evidence Coverage %** and explain why unknown data is never scored positively.
3. **Load Live Amenities** — open the **Amenities** tab and click *Load Live POIs* (or explain graceful `unavailable` fallback when offline). Note straight-line distance disclosure.
4. **Urban Change & Environmental Screening** — switch to **Change & Env** tab. Show Bhoj Wetland's validated 2017–2024 gradient (−2.0% shoreline vs +17.4% outer belt) and explicitly state it is a *screening layer*, not a parcel-level FTL/flood certification.
5. **Adjust Profile Weights** — switch profile between *Commute Priority* and *Environment-Conscious* and click *Recalculate Score* to demonstrate transparent, deterministic score shifts.
6. **Compare Trade-offs** — switch to **Compare** tab to show the 3 shortlisted candidates side-by-side with explicit trade-offs rather than declaring a guaranteed winner.
7. **Export Research Brief** — click *Print / Save PDF* or *CSV* to show the shareable deliverable with timestamp, sources, and disclaimer.
8. **Close with Pilot Plan** — one city (Bhopal / Bhoj Wetland corridor), one user segment (homebuyers & small land consultants), validating with 5–10 target user interviews before expanding to licensed feeds.

---

## 5. Known Limitations & Non-Claims

- **Not a valuation or ROI model** — prices shown in demo records are illustrative sample data.
- **No legal/title/zoning/FTL certification** — wetland distance rings are screening-level context derived from Sentinel-2 MNDWI.
- **Regional urban-change uncertainty** — validated Bhoj Wetland growth (+13.9% all-zones, normalized upper bound) carries roughly ±10 percentage points of uncertainty and reflects the wider area, not a single parcel.
- **Distance vs travel time** — MVP connectivity measures straight-line proximity to mapped OSM transit/roads, not live traffic or routing ETA.
- **No automated visual browser test** — UI changes were verified via `oxlint` (0 warnings/errors) and `vite build`; perform a quick manual visual walkthrough before live demo.
