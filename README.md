# TerraSight

### Geospatial Intelligence for Urban Growth & Environmental Change

\<p align="center">
&#x20; \<img src="./assets/readme/hero.png" width="100%" alt="TerraSight — Satellite-powered urban change detection and geospatial intelligence platform">
\</p>

\<p align="center">
&#x20; \<b>Observe the Earth. Understand urban change. Discover development patterns.\</b>
\</p>

\<p align="center">
&#x20; \<img src="./assets/readme/typing-tagline.gif" width="900" alt="Sentinel-2 L2A · AMCBI · Urban Growth · Wetland Encroachment">
\</p>

\<p align="center">
&#x20; \<a href="[https://www.python.org/](https://www.python.org/)">\<img src="[https://img.shields.io/badge/Python-3.14%2B-3776AB?style=for-the-badge&logo=python&logoColor=white](https://img.shields.io/badge/Python-3.14%2B-3776AB?style=for-the-badge\&logo=python\&logoColor=white)" alt="Python">\</a>
&#x20; \<a href="[https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)">\<img src="[https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge\&logo=fastapi\&logoColor=white)" alt="FastAPI">\</a>
&#x20; \<a href="[https://earthengine.google.com/](https://earthengine.google.com/)">\<img src="[https://img.shields.io/badge/Imagery-Google_Earth_Engine-4285F4?style=for-the-badge&logo=googleearth&logoColor=white](https://img.shields.io/badge/Imagery-Google_Earth_Engine-4285F4?style=for-the-badge\&logo=googleearth\&logoColor=white)" alt="Google Earth Engine">\</a>
&#x20; \<a href="[https://react.dev/](https://react.dev/)">\<img src="[https://img.shields.io/badge/Frontend-React_19-61DAFB?style=for-the-badge&logo=react&logoColor=black](https://img.shields.io/badge/Frontend-React_19-61DAFB?style=for-the-badge\&logo=react\&logoColor=black)" alt="React">\</a>
&#x20; \<a href="[https://leafletjs.com/](https://leafletjs.com/)">\<img src="[https://img.shields.io/badge/Mapping-Leaflet-199900?style=for-the-badge&logo=leaflet&logoColor=white](https://img.shields.io/badge/Mapping-Leaflet-199900?style=for-the-badge\&logo=leaflet\&logoColor=white)" alt="Leaflet">\</a>
\</p>

---

## Overview

**TerraSight** is a geospatial intelligence platform that uses satellite imagery, spectral analysis, and spatial analytics to study how cities and landscapes change over time.

Built on Copernicus Sentinel-2 Level-2A imagery and Google Earth Engine, TerraSight provides an interactive environment for detecting built-up expansion, comparing land-cover patterns across time, examining wetland encroachment, and exploring geospatial indicators.

The platform combines a React-based mapping workbench with a Python-powered FastAPI backend and a remote sensing pipeline built around the Advanced Multispectral Constraint-Based Built-up Index (AMCBI).

Its current focus is **urban expansion detection and environmental change analysis**. The broader vision is to evolve TerraSight into a geospatial intelligence platform that can help understand urban development patterns and, eventually, support real-estate research and location-level investment analysis.

> TerraSight is a remote-sensing and spatial-analysis tool. Satellite-detected changes are indicators of land-surface change, not direct confirmation of construction activity, property value, or investment returns.

---

## Core Capabilities

\<p align="center">
&#x20; \<img src="./assets/readme/showcase-wall.png" width="100%" alt="TerraSight interactive geospatial workbench and analytics panels">
\</p>

### Interactive Geospatial Workbench

Explore satellite-derived results through an interactive React and Leaflet interface.

- **Overlay Mode:** Display geospatial analysis layers directly on the map.
- **Before/After Swipe:** Compare two time periods through a split-map interface.
- **Probe Mode:** Inspect spectral characteristics and detected transitions at a selected coordinate.
- **Samples Mode:** Explore reference samples and accuracy-assessment workflows.
- **Global Location Search:** Search for cities, lakes, and study locations.
- **Custom Areas of Interest:** Draw or define a geographic area for analysis.
- **Multi-Layer Visualization:** Explore synchronized urban, spectral, wetland, and change-detection layers.

### Urban Expansion Detection

TerraSight compares built-up land patterns across two time periods using Sentinel-2 imagery.

The analysis includes:

- AMCBI-based built-up area extraction
- Bi-temporal change detection
- Confident built-up gain identification
- Change and instability diagnostics
- Minimum mapping unit filtering
- Radiometric normalization between observation periods
- Comparison with established spectral indices

### Wetland Encroachment Analysis

Explore changes in built-up land around water bodies and wetland boundaries.

- Open-water extent mapping
- Shoreline distance-ring analysis
- Built-up area estimation across distance zones
- Spatial comparison of urban growth near and away from shorelines
- Environmental change visualization

### Spectral Analysis & Calibration

Investigate the spectral characteristics of built-up land and compare AMCBI with other remotely sensed indices.

- AMCBI
- NDBI
- NBI
- BAEI
- MNDWI
- NDVI
- Blue-to-SWIR1 ratio (`k`)
- Spectral scatter and separability analysis
- Accuracy assessment and calibration diagnostics

### Multi-Year Urban Trajectory

Analyze built-up and water-area trajectories across multiple observation years to explore longer-term spatial change patterns.

### GIS Data Export

Export analysis outputs for use in external GIS and research workflows.

Supported formats include:

- GeoJSON
- Shapefile
- GeoTIFF
- CSV analysis reports

---

## System Architecture

\<p align="center">   \<picture>     \<source media="(prefers-color-scheme: dark)" srcset="./assets/readme/arch-dark.svg">     \<source media="(prefers-color-scheme: light)" srcset="./assets/readme/arch-light.svg">     \<img src="./assets/readme/arch-light.svg" width="100%" alt="TerraSight system architecture">   \</picture> \</p>

TerraSight uses a modular architecture that separates the user interface, API layer, remote sensing pipeline, and imagery provider.

| Component       | Technology                | Responsibility                                     |
| --------------- | ------------------------- | -------------------------------------------------- |
| Frontend        | React 19, Vite 8          | Interactive workbench and dashboard                |
| Map Engine      | Leaflet                   | Geographic visualization and layer interaction     |
| Backend         | FastAPI, Python           | API endpoints, analysis orchestration, and exports |
| Remote Sensing  | Google Earth Engine       | Satellite imagery retrieval and processing         |
| Imagery         | Copernicus Sentinel-2 L2A | Multispectral surface reflectance data             |
| Data Processing | Earth Engine, Python      | Spectral indices, normalization, change detection  |
| Testing         | Pytest, frontend linting  | Algorithm and API contract verification            |

### Change Detection Pipeline

Each bi-temporal analysis follows a sequence of processing and filtering steps.

1. **Satellite Imagery Acquisition**
   Retrieve Sentinel-2 Surface Reflectance imagery for the selected area and observation periods.

2. **Seasonal Matching**
   Compare observations from equivalent seasonal windows to reduce seasonal vegetation and water-level effects.

3. **Cloud and Scene Masking**
   Apply selected cloud-masking methods to identify suitable satellite observations.

4. **Composite Generation**
   Generate representative imagery for the selected time periods.

5. **Radiometric Normalization**
   Apply Pseudo-Invariant Feature (PIF) normalization to reduce inter-period reflectance differences.

6. **Spectral Index Computation**
   Calculate AMCBI and supporting indices for built-up land, vegetation, water, and spectral diagnostics.

7. **Bi-Temporal Comparison**
   Compare the resulting built-up masks to identify potential expansion, loss, and instability.

8. **Change Filtering**
   Apply confidence margins and minimum mapping unit filtering to reduce isolated and uncertain changes.

9. **Spatial Analysis and Export**
   Generate map layers, statistics, wetland distance-ring results, and GIS-compatible outputs.

---

## Remote Sensing Methodology

TerraSight implements the **Advanced Multispectral Constraint-Based Built-up Index (AMCBI)** based on the research paper included in the repository:

*Smitha et al., "Built-up area mapping for sustainable urban planning," Applied Geomatics, 2026.*

The implementation is adapted for Sentinel-2 Level-2A bottom-of-atmosphere surface reflectance.

### AMCBI and Spectral Constraints

The implementation uses a Blue-to-SWIR1 spectral ratio:

`k = Blue / SWIR1`

The current configured constraint range is:

`0.42 ≤ k ≤ 1.0`

The pipeline also incorporates:

- PIF-based radiometric normalization
- Symmetric change-confidence margins
- Minimum mapping unit filtering
- Cloud and seasonal consistency controls

These constraints aim to reduce confusion between built-up surfaces, bare soil, water, and other spectrally similar land-cover types.

### Supporting Index Benchmarks

TerraSight compares AMCBI against conventional spectral indices, including:

| Index | Purpose                                       |
| ----- | --------------------------------------------- |
| NDBI  | Built-up area identification                  |
| NBI   | Built-up surface characterization             |
| BAEI  | Built-up area enhancement                     |
| MNDWI | Water-body mapping                            |
| NDVI  | Vegetation characterization                   |
| AMCBI | Constraint-based built-up area identification |

Index comparison and calibration workflows are provided to help evaluate performance and understand classification behavior.

---

## Study Locations

TerraSight currently includes seven curated study presets:

| Study Location | Region                 |
| -------------- | ---------------------- |
| Bhoj Wetland   | Bhopal, Madhya Pradesh |
| Vembanad Lake  | Kerala                 |
| Nainital       | Uttarakhand            |
| Udaipur Lakes  | Rajasthan              |
| Hyderabad      | Telangana              |
| Bengaluru      | Karnataka              |
| Nashik         | Maharashtra            |

The platform also supports location search and custom geographic areas of interest.

**Note:** Curated presets and benchmark results do not establish equal validation accuracy across all locations. Results for new areas should be interpreted carefully and independently evaluated.

---

## Case Study: Bhoj Wetland, Bhopal

The repository includes a reference analysis of built-up land change around the Bhoj Wetland system in Bhopal.

The analysis compares 2017 and 2024 observations using matched seasonal windows, radiometric normalization, AMCBI filtering, and shoreline distance-ring analysis.

The reference study examines:

- Built-up land distribution across shoreline distance zones
- Changes in built-up area between observation periods
- Confident gain and detected loss
- Water-area variation
- Spatial patterns of development around the wetland

The Bhoj Wetland study is included as a research and benchmark workflow, not as a universal model of urban expansion behavior.

---

## Scientific Limitations

TerraSight is designed to support geospatial exploration and remote-sensing analysis. Its outputs must be interpreted within the limitations of satellite data and classification methods.

- **10 m spatial resolution:** Sentinel-2 pixels represent neighborhood-scale land-cover patterns, not individual property plots or building boundaries.
- **Seasonal effects:** Changes in vegetation, soil moisture, and water levels can introduce false change signals.
- **Spectral ambiguity:** Built-up land may be confused with bare soil, rock, or other similar surfaces.
- **Radiometric variation:** Atmospheric and sensor-processing differences may affect comparisons across years.
- **Change interpretation:** Detected built-up loss does not necessarily mean demolition or removal of buildings.
- **Classification uncertainty:** Algorithmic thresholds and filters may produce false positives or false negatives.
- **Geographic transferability:** Calibration and validation at one study location do not guarantee equivalent performance elsewhere.
- **Real-estate applicability:** Satellite-derived urban growth alone cannot establish property prices, rental yields, future appreciation, or investment profitability.

TerraSight should be treated as an analytical tool rather than a substitute for ground surveys, cadastral records, or independent property-market research.

---

## Technology Stack

\<p align="center">
&#x20; \<img src="./assets/readme/tech-stack.svg" width="100%" alt="TerraSight technology stack">
\</p>

### Frontend

- React 19
- Vite 8
- Leaflet
- Leaflet Draw
- JavaScript
- Interactive geospatial layer rendering

### Backend

- Python 3.14+
- FastAPI
- Uvicorn
- Earth Engine Python API
- Pydantic
- Server-Sent Events (SSE)

### Geospatial Processing

- Google Earth Engine
- Copernicus Sentinel-2 L2A
- AMCBI
- NDBI, NBI, BAEI, MNDWI, NDVI
- Radiometric normalization
- Spatial filtering and change analysis

### Testing and Verification

- Pytest
- API contract tests
- Spectral equation tests
- Change-filter tests
- Frontend linting and production builds

---

## API Reference

TerraSight exposes a REST API through FastAPI.

| Endpoint                            | Purpose                                            |
| ----------------------------------- | -------------------------------------------------- |
| `GET /health`                       | Backend health and Earth Engine status             |
| `GET /api/benchmarks`               | Retrieve offline benchmark datasets                |
| `POST /api/change-detection`        | Run bi-temporal change analysis                    |
| `POST /api/change-detection/stream` | Stream analysis progress and results               |
| `POST /api/timeseries`              | Analyze multi-year built-up and water trajectories |
| `POST /api/inspect-point`           | Inspect spectral characteristics at a coordinate   |
| `POST /api/accuracy-assessment`     | Evaluate classification accuracy and separability  |
| `GET /api/export-csv/{analysis_id}` | Export analysis statistics                         |
| `POST /api/export`                  | Request GIS data export                            |

Interactive API documentation is available through FastAPI's `/docs` endpoint when the backend is running.

---

## Installation & Local Setup

### Requirements

- Python 3.14 or a compatible version supported by the backend dependencies
- Node.js and npm
- Git (optional)
- Visual Studio Code or another development environment
- Google account
- Registered Google Cloud Project with Earth Engine access

### 1. Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd TerraSight
```

### 2. Configure the Backend

```bash
cd backend

python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

macOS / Linux:

```bash
source .venv/bin/activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file:

```bash
copy .env.example .env
```

On macOS / Linux:

```bash
cp .env.example .env
```

### 3. Configure Google Earth Engine

Register your Google Cloud Project for Earth Engine access:

[https://code.earthengine.google.com/register](https://code.earthengine.google.com/register)

Enable the Earth Engine API in Google Cloud Console and configure the project ID in your backend `.env` file.

```env
GEE_PROJECT_ID=your-google-cloud-project-id
```

Authenticate locally:

```bash
earthengine authenticate
```

Verify authentication:

```bash
python scripts/verify_gee_auth.py
```

Earth Engine authentication is required for live satellite processing.

### 4. Start the Backend

From the `backend` directory:

```bash
uvicorn app.main:app --port 8000
```

Backend health:

[http://localhost:8000/health](http://localhost:8000/health)

API documentation:

[http://localhost:8000/docs](http://localhost:8000/docs)

### 5. Start the Frontend

Open a second terminal:

```bash
cd frontend
npm install
```

Create the frontend environment file:

```bash
copy .env.example .env
```

On macOS / Linux:

```bash
cp .env.example .env
```

Run the development server:

```bash
npm run dev
```

Open the local workbench:

[http://localhost:5173](http://localhost:5173)

### Offline Benchmark Mode

TerraSight includes benchmark data that can be explored without live Earth Engine authentication through the **Paper Benchmark** feature.

Offline benchmark mode is useful for exploring the interface and reference results. It does not replace live imagery processing.

---

## Testing

The repository includes automated tests for key remote-sensing calculations and API behavior.

Run backend tests:

```bash
cd backend
python -m pytest tests/ -q
```

Run frontend linting:

```bash
cd frontend
npm run lint
```

The test suite covers areas such as:

- AMCBI reference equations
- Spectral index calculations
- Change-detection filtering
- Seasonal date rules
- Accuracy and separability metrics
- API routes and streaming contracts

Passing unit or mocked API tests does not by itself prove that live satellite analysis is accurate for every geographic area.

---

## Repository Structure

```text
TerraSight/
├── reference research paper.pdf
├── render.yaml
├── backend/
│   ├── SETUP.md
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── models/
│   │   ├── routers/
│   │   └── services/
│   ├── scripts/
│   └── tests/
└── frontend/
    ├── package.json
    └── src/
        ├── App.jsx
        ├── layers.js
        ├── presets.js
        ├── api/
        └── components/
```

---

## Project Vision

TerraSight is being developed with a broader goal of making satellite-derived geospatial intelligence more accessible and useful for understanding real-world development.

Potential future directions include:

- Urban growth hotspot identification
- Locality-level development trend analysis
- Infrastructure and connectivity overlays
- Environmental and flood-risk context
- Geospatial indicators for real-estate research
- AI-assisted interpretation of spatial trends
- Data-driven location comparison and reporting

These are future development directions, not necessarily implemented features of the current version.

---

## Acknowledgements

TerraSight builds upon publicly available satellite data, geospatial technologies, and remote-sensing research.

- [Copernicus Sentinel-2](https://dataspace.copernicus.eu/)
- [Google Earth Engine](https://earthengine.google.com/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [React](https://react.dev/)
- [Leaflet](https://leafletjs.com/)
- [AMCBI Research Paper](reference%20research%20paper.pdf)

---

\<p align="center">
&#x20; \<b>TerraSight\</b>\<br>
&#x20; \<sub>Geospatial Intelligence for Urban Growth & Environmental Change\</sub>\<br>
&#x20; \<sub>Observe the Earth. Understand the change.\</sub>
\</p>
