# TerraSight Build Log

Tracks milestone execution, test verification, changed files, GitHub checkpoint commits, and known issues per the *TerraSight Market-Ready Product & Antigravity Execution Plan*.

---

## M0 — Audit & Baseline

- **Goal:** Inspect existing repository structure, git state/remotes, backend/frontend dependencies, GIS workflows, secrets hygiene, and baseline test/lint/build status. Fix minor hygiene issues (`.gitignore`, `frontend/.env.example`).
- **Date:** 2026-12-28
- **Branch / Remote:** `main` → `https://github.com/SoumitDasgupta/TerraSight.git`
- **Baseline commit:** `d77b5ad` ("Update README with polished TerraSight documentation")

### Audit Findings
- **Frontend:** React 19.2.8 + Vite 8.2.0 + Leaflet 1.9.4 + `react-leaflet` 5.0.0 + `leaflet-draw` + `lucide-react` + `axios` + `oxlint`. Fonts: Geist Variable, Geist Mono Variable, Space Grotesk Variable.
- **Backend:** FastAPI + Uvicorn + Pydantic + `earthengine-api` + `python-dotenv` + `httpx` + `pytest`. Python 3.13.3 in `backend/.venv`.
- **GIS / Satellite Pipeline (preserved):**
  - `backend/app/services/amcbi.py` (AMCBI with L2A-calibrated `K_MIN=0.42`, `K_MAX=1.0`)
  - `backend/app/services/change_detection.py` (bi-temporal change detection with SSE streaming)
  - `backend/app/services/change_filters.py` (hysteresis margin `0.02`, MMU `11` px)
  - `backend/app/services/normalization.py` (PIF mean-sigma normalization)
  - `backend/app/services/wetland.py` (Bhoj Wetland distance-ring encroachment analysis)
  - `backend/app/services/timeseries.py`, `inspector.py`, `accuracy.py`, `benchmarks.py`
- **Secrets hygiene:** `backend/.env` and `frontend/.env` exist locally and are gitignored. No secrets tracked in git.
- **Issues logged during audit:**
  1. `.gitignore` line 1 contained malformed prefix `python -m venv .venv__pycache__/`. **Fixed.**
  2. `frontend/.env.example` line 1 had concatenated URL + comment. **Fixed.**
  3. `backend/app/main.py` OpenAPI title still references `MapMaxxing`. (To update in M1.)
  4. `backend/routers/change_detection.py` CSV export filename still references `mapmaxxing_report`. (To update in M7/M8.)
  5. `TerraSight_Market_Ready_Product_and_Antigravity_Build_Plan.pdf` is untracked in repo root — preserved untouched and not staged.

### Baseline Verification
- Backend tests (`backend/.venv/Scripts/python.exe -m pytest tests/ -q` from `backend/`): **69 passed, 1 warning** (8.02s).
- Frontend lint (`npm run lint` in `frontend/`): **0 warnings, 0 errors**.
- Frontend build (`npm run build` in `frontend/`): **Passed** (11.89s).

### Changed Files
- `.gitignore`
- `frontend/.env.example`
- `docs/BUILD_LOG.md`
- **Commit:** `014e4d4` (pushed to `origin/main`)

---

## M1 — Product Foundation

- **Goal:** Establish TerraSight Property Intelligence branding, design tokens, reusable non-color-only trust/evidence status badges (`Live`, `Cached`, `User-entered`, `Demo`, `Modeled`, `Unavailable`), and clean workspace CSS foundation while keeping all existing GIS/satellite functionality intact.
- **Date:** 2026-12-28

### Verification
- Backend tests (`pytest tests/ -q` after updating `test_api_routes.py` version assertion to `0.3.0`): **69 passed** (0 failures).
- Frontend lint (`oxlint`): **0 warnings, 0 errors**.
- Frontend build (`vite build`): **Passed**.

### Changed Files
- `backend/app/main.py`
- `backend/app/routers/change_detection.py`
- `backend/tests/test_api_routes.py`
- `frontend/index.html`
- `frontend/src/main.jsx`
- `frontend/src/terrasight.css`
- `frontend/src/components/TopBar.jsx`
- `frontend/src/components/EvidenceBadge.jsx`
- `docs/BUILD_LOG.md`
- **Commit:** `97f4c85` (pushed to `origin/main`)

---

## M2 — Property Workspace (SQLite Persistence & CRUD API)

- **Goal:** Add lightweight SQLite persistence (`backend/app/db.py`), strict Pydantic validation (`backend/app/models/property_schemas.py`), CRUD API (`/api/properties`, `/api/properties/load-demo`, `/api/profiles`), 4 clearly-labeled demo properties in Bhopal / Bhoj Wetland, and 4 built-in decision profiles.
- **Date:** 2026-12-28

### Verification
- Backend tests (`pytest tests/ -q`): **73 passed, 1 warning** (4.96s), including isolated SQLite persistence, demo-preservation, CRUD lifecycle, and HTTP validation tests (lat/lon bounds rejected with 422).

### Changed Files
- `backend/app/db.py`
- `backend/app/models/property_schemas.py`
- `backend/app/routers/properties.py`
- `backend/app/main.py`
- `backend/tests/test_properties_db.py`
- `docs/BUILD_LOG.md`
- **Commit:** `0eda652` (pushed to `origin/main`)

---

## M3–M5 (Backend) — Provider Adapters, POI Evidence & Explainable Score Engine

- **Goal:** Add isolated geocoding & OpenStreetMap Overpass POI adapters with SQLite caching and honest offline degradation (`backend/app/services/providers.py`), deterministic multi-criteria scoring engine that separates suitability score from evidence coverage % (`backend/app/services/scoring.py`), data source registry, integration status endpoint, and CSV brief export.
- **Date:** 2026-12-28

### Verification
- Backend tests (`pytest tests/ -q`): **82 passed, 1 warning** (6.05s), covering coordinate parsing, haversine sanity, offline fallback, secret hygiene, unknown-data coverage honesty, deterministic profile weighting, and trade-off comparison.

### Changed Files
- `backend/app/services/providers.py`
- `backend/app/services/scoring.py`
- `backend/app/routers/properties.py`
- `backend/tests/test_providers.py`
- `backend/tests/test_scoring.py`
- `docs/BUILD_LOG.md`
- **Commit:** `e4a6390` (pushed to `origin/main`)

---

## M6–M9 (Frontend) — Research Workspace, Evidence Cards, Compare Matrix, GIS Bridge & Research Brief

- **Goal:** Build the map-centric TerraSight Property Intelligence UI (`ResearchWorkspace`), reusable `PropertyFormModal`, side-by-side trade-off `CompareView` (sticky headers, container-query responsive table, no misleading guaranteed winner), `SourcesView` (data source registry + integration checklist), print/PDF Research Brief + CSV export, and preserve the complete existing Sentinel-2 GIS Lab behind the top-bar workspace switcher.
- **Date:** 2026-12-28

### Verification
- Frontend lint (`oxlint`): **0 warnings, 0 errors** across 25 files.
- Frontend build (`vite build`): **Passed** (6.38s; `dist/assets/index-*.js` 599.85 kB, CSS 64.45 kB).
- Accessibility: semantic `role="tablist"` with non-color-only border underline, `role="region"` + `tabIndex={0}` on scrollable comparison table, keyboard-accessible property cards, and icon+text trust status badges.

### Changed Files
- `frontend/src/api/propertyClient.js`
- `frontend/src/components/PropertyFormModal.jsx`
- `frontend/src/components/ResearchWorkspace.jsx`
- `frontend/src/components/CompareView.jsx`
- `frontend/src/components/SourcesView.jsx`
- `frontend/src/components/TopBar.jsx`
- `frontend/src/App.jsx`
- `docs/BUILD_LOG.md`
- **Commit:** `ad6eae4` (pushed to `origin/main`)

---

## M10 — Release Package & Documentation

- **Goal:** Provide Windows setup/run instructions, architecture notes, optional credentials table, 3–4 minute hackathon demo script, and known limitations in `docs/RELEASE_GUIDE.md`.
- **Date:** 2026-12-28

### Verification
- Backend tests: **82 passed, 1 warning** (all existing GIS/AMCBI + new SQLite, provider, scoring tests green).
- Frontend lint (`oxlint`): **0 warnings, 0 errors** across 25 files.
- Frontend build (`vite build`): **Passed**.
- Untracked PDF `TerraSight_Market_Ready_Product_and_Antigravity_Build_Plan.pdf` preserved untouched.

### Changed Files
- `docs/RELEASE_GUIDE.md`
- `docs/BUILD_LOG.md`
