# 🌍 TerraSight
### Geospatial Intelligence for Urban Growth

<p align="center">
  <strong>See how cities grow. Detect what changes. Understand what gets lost.</strong>
</p>

<p align="center">
  A satellite-powered geospatial intelligence platform for urban expansion detection, land-cover change analysis, and wetland monitoring.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/FastAPI-Python-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/Google_Earth_Engine-4285F4?style=for-the-badge&logo=googleearth&logoColor=white" />
  <img src="https://img.shields.io/badge/Sentinel--2-Earth_Observation-2E8B57?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Leaflet-Interactive_Maps-199900?style=for-the-badge&logo=leaflet&logoColor=white" />
</p>

---

## 🛰️ Overview

Urban landscapes are constantly evolving. Cities expand, infrastructure develops, and natural ecosystems face increasing pressure from human activity.

**TerraSight** transforms satellite imagery into actionable geospatial insights by analyzing built-up land patterns across different time periods.

Using Sentinel-2 satellite imagery, Google Earth Engine, and a custom spectral classification approach called **AMCBI (Advanced Multispectral Constraint-Based Built-up Index)**, TerraSight helps visualize and investigate urban growth and potential land-cover changes.

The platform combines remote sensing, geospatial analysis, and an interactive GIS workbench to make satellite-based change detection more accessible.

## ✨ Key Features

### 🏙️ Urban Expansion Detection
- Detect changes in built-up land between two time periods.
- Visualize newly developed, persistent, and potentially lost built-up areas.
- Analyze urban expansion patterns across selected regions.
- Explore built-up gain, loss, and classification instability.

### 🌿 Wetland & Ecosystem Monitoring
- Investigate potential encroachment around wetland boundaries.
- Analyze land-cover changes within configurable wetland buffer zones.
- Visualize changes across different surrounding distance rings.
- Explore areas where urban development may be interacting with sensitive landscapes.

### 🗺️ Interactive GIS Workbench
- Interactive map interface powered by React and Leaflet.
- Before-and-after imagery comparison.
- Swipe-based visual comparison of different time periods.
- Overlay, probe, and sample analysis modes.
- Search for locations and define custom Areas of Interest (AOIs).
- Explore curated regional study presets.

### 📊 Geospatial Analytics
- Multi-year urban growth trajectories.
- Built-up gain, loss, and instability analysis.
- Spectral index comparisons.
- Point-level pixel inspection.
- Accuracy assessment workflows.
- Interactive result layers for exploring spatial patterns.

### 📁 Data Export
Export analytical results for further GIS processing and research.

- CSV
- GeoJSON
- Shapefile
- GeoTIFF

## 🧠 How It Works

```mermaid
flowchart TD
    A["🛰️ Sentinel-2 Satellite Imagery"] --> B["Google Earth Engine"]
    B --> C["Image Filtering & Preprocessing"]
    C --> D["PIF-Based Normalization"]
    D --> E["AMCBI Spectral Classification"]
    E --> F["Bi-temporal Change Detection"]
    F --> G["Urban Growth & Land-cover Analysis"]
    G --> H["FastAPI Backend"]
    H --> I["React + Leaflet GIS Workbench"]
    I --> J["Interactive Maps, Analytics & Exports"]
```

## 🔬 Analytical Approach

TerraSight uses **AMCBI — Advanced Multispectral Constraint-Based Built-up Index** — as its custom built-up classification approach.

The analytical workflow includes:

- Multispectral Sentinel-2 imagery processing.
- Spectral constraints for built-up land classification.
- PIF-based image normalization.
- Bi-temporal comparison of classified imagery.
- Hysteresis-based change stabilization.
- Minimum mapping unit filtering to reduce isolated noise.
- Spatial analysis of detected changes.

The platform is designed to investigate land-cover patterns and identify areas of potential urban expansion.

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| Frontend | React 19 |
| Build Tool | Vite |
| Mapping | Leaflet |
| Backend | FastAPI |
| Processing | Python |
| Satellite Data | Copernicus Sentinel-2 |
| Geospatial Platform | Google Earth Engine |
| Image Analysis | AMCBI & multispectral processing |
| Data Formats | CSV, GeoJSON, Shapefile, GeoTIFF |
| Location Search | OpenStreetMap Nominatim |

## 📍 Study Areas

TerraSight includes curated study presets for exploring urban expansion and land-cover change in selected regions.

| Region | Focus |
|---|---|
| Bhoj Wetland, Bhopal | Wetland surroundings & urban pressure |
| Vembanad Lake, Kerala | Wetland and settlement patterns |
| Nainital | Urban development around a lake environment |
| Udaipur Lakes | Urban growth near lake systems |
| Hyderabad | Urban expansion |
| Bengaluru | Urban growth and land-cover change |
| Nashik | Urban expansion |

Users can also search for other locations and define custom Areas of Interest.

## 🚀 Getting Started

### Prerequisites

- Python 3.10+ (or a compatible version required by your dependencies)
- Node.js and npm
- Google Earth Engine account
- Google Cloud Project configured for Earth Engine access

### 1. Clone the Repository

```bash
git clone https://github.com/SoumitDasgupta/TerraSight.git
cd TerraSight
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure Google Earth Engine

Create a `.env` file in the backend directory:

```env
GEE_PROJECT_ID=your_google_cloud_project_id
```

Authenticate Earth Engine:

```bash
earthengine authenticate
```

Start the backend:

```bash
uvicorn app.main:app --reload --port 8000
```

> If your backend entry point differs, use the appropriate module path from your project structure.

### 4. Frontend Setup

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

### 5. Open TerraSight

Visit the local Vite URL shown in your terminal, typically:

```text
http://localhost:5173
```

Backend services typically run at:

```text
http://localhost:8000
```

## 🔌 Backend API

| Endpoint | Purpose |
|---|---|
| `/health` | Backend health check |
| `/api/benchmarks` | Benchmark and study data |
| `/api/change-detection` | Change detection analysis |
| `/api/change-detection/stream` | Streaming change detection results |
| `/api/timeseries` | Multi-year analysis |
| `/api/inspect-point` | Point-level spectral inspection |
| `/api/accuracy-assessment` | Classification accuracy assessment |

The backend also supports analytical result export workflows.

## ⚠️ Scientific Considerations

TerraSight is an exploratory remote-sensing and geospatial analysis platform. Its outputs should be interpreted with care.

- Sentinel-2 imagery has a spatial resolution of approximately 10 metres for key visible and near-infrared bands. It is not suitable for identifying individual rooftops, property boundaries, or parcel-level details.
- Spectral classification is not equivalent to ground-truth land-cover mapping.
- Seasonal variation, vegetation conditions, soil moisture, shadows, and image quality can influence classification results.
- Detected built-up loss does not necessarily indicate demolition or removal of infrastructure.
- Classification thresholds and calibration may perform differently across regions.
- Satellite-based urban growth analysis alone cannot establish property prices, investment returns, or real-estate demand.

TerraSight is intended to support spatial exploration and research, not replace field verification or authoritative land records.

## 🔭 Future Directions

Potential future extensions include:

- Real-estate geospatial analytics.
- Infrastructure accessibility analysis.
- Urban development suitability mapping.
- Improved regional classification calibration.
- Integration of additional satellite and geospatial datasets.
- More advanced land-cover classification and validation workflows.

These are planned directions rather than claims about currently implemented features.

## 🎯 Project Vision

TerraSight aims to bridge the gap between satellite imagery and practical geospatial intelligence.

By combining remote sensing, spatial analytics, and interactive mapping, it provides a foundation for exploring how cities expand, how land cover changes, and how urban development interacts with the natural environment.

**Observe the land. Understand the change. See the bigger picture.**

---

<p align="center">
  <strong>TerraSight 🌍</strong><br>
  <em>Geospatial Intelligence for Urban Growth</em>
</p>
