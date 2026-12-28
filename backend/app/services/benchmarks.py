"""Validated study site presets and published reference benchmarks.

Includes:
  1. All curated Indian study sites from Smitha et al. (Applied Geomatics 2026)
     plus the calibrated Bhoj Wetland Ramsar study boundary.
  2. Bhopal/Bhoj Wetland labeled reference points (from scripts/calibrate_k.py)
     for immediate accuracy & k-calibration validation.
  3. Published & locally verified benchmark results from CLAUDE.md and the paper
     (Tables 1-5 & Fig. 2a) so users can inspect validated science even before
     authenticating Earth Engine or while comparing their live run.
"""

from app.services.accuracy import evaluate_samples_pure

STUDY_SITES: list[dict] = [
    {
        "id": "bhoj",
        "name": "Bhoj Wetland, Bhopal",
        "region": "Madhya Pradesh, India",
        "climate": "Sub-tropical humid · Ramsar Wetland",
        "note": "Upper and Lower Lakes plus the urban margin: Ramsar site (2002) and Van Vihar buffer.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[77.22, 23.18], [77.48, 23.18], [77.48, 23.32], [77.22, 23.32], [77.22, 23.18]]],
        },
        "bounds": [[23.18, 77.22], [23.32, 77.48]],
        "year1": 2017,
        "year2": 2024,
        "include_wetland": True,
        "paper_growth_pct": 31.8,
    },
    {
        "id": "vembanad",
        "name": "Vembanad Lake, Kerala",
        "region": "Kerala, India",
        "climate": "Tropical monsoon · Coastal wetland",
        "note": "Paper test site 1: urban pockets interspersed with dense paddy and coastal backwaters.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[76.26, 9.52], [76.48, 9.52], [76.48, 9.76], [76.26, 9.76], [76.26, 9.52]]],
        },
        "bounds": [[9.52, 76.26], [9.76, 76.48]],
        "year1": 2018,
        "year2": 2024,
        "include_wetland": True,
        "paper_f1": 0.97,
    },
    {
        "id": "nainital",
        "name": "Nainital, Uttarakhand",
        "region": "Lesser Himalaya, India",
        "climate": "Sub-tropical humid · High-relief (~2000m)",
        "note": "Paper test site 2: steep forested slopes and Nainital Lake where NDBI/BAEI misclassify bare slopes.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[79.40, 29.34], [79.51, 29.34], [79.51, 29.43], [79.40, 29.43], [79.40, 29.34]]],
        },
        "bounds": [[29.34, 79.40], [29.43, 79.51]],
        "year1": 2018,
        "year2": 2024,
        "include_wetland": True,
        "paper_f1": 0.96,
    },
    {
        "id": "udaipur",
        "name": "Udaipur Lakes, Rajasthan",
        "region": "Rajasthan, India",
        "climate": "Tropical arid · Bare rock/soil challenge",
        "note": "Paper validation site: Fateh Sagar & Pichola lakes surrounded by bright rock and arid bare soil.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[73.63, 24.53], [73.76, 24.53], [73.76, 24.64], [73.63, 24.64], [73.63, 24.53]]],
        },
        "bounds": [[24.53, 73.63], [24.64, 73.76]],
        "year1": 2017,
        "year2": 2024,
        "include_wetland": True,
        "paper_f1": 0.95,
    },
    {
        "id": "hyderabad",
        "name": "Hyderabad, Telangana",
        "region": "Deccan Plateau, India",
        "climate": "Sub-tropical steppe · Rapid peri-urban sprawl",
        "note": "Paper validation site: Hussainsagar Lake & IT corridor rapid impervious expansion.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[78.32, 17.34], [78.55, 17.34], [78.55, 17.50], [78.32, 17.50], [78.32, 17.34]]],
        },
        "bounds": [[17.34, 78.32], [17.50, 78.55]],
        "year1": 2017,
        "year2": 2024,
        "include_wetland": True,
        "paper_f1": 0.96,
    },
    {
        "id": "bengaluru",
        "name": "Bengaluru, Karnataka",
        "region": "Karnataka, India",
        "climate": "Sub-tropical steppe · Urban lakes & sprawl",
        "note": "Paper validation site: Bellandur/Varthur wetland margin and fast outer ring expansion.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[77.52, 12.88], [77.74, 12.88], [77.74, 13.06], [77.52, 13.06], [77.52, 12.88]]],
        },
        "bounds": [[12.88, 77.52], [13.06, 77.74]],
        "year1": 2017,
        "year2": 2024,
        "include_wetland": True,
        "paper_f1": 0.97,
    },
    {
        "id": "nashik",
        "name": "Nashik, Maharashtra",
        "region": "Maharashtra, India",
        "climate": "Sub-tropical humid · Godavari basin",
        "note": "Paper validation site: high bare-rock outcrops testing constraint-based soil elimination.",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[73.71, 19.93], [73.88, 19.93], [73.88, 20.06], [73.71, 20.06], [73.71, 19.93]]],
        },
        "bounds": [[19.93, 73.71], [20.06, 73.88]],
        "year1": 2017,
        "year2": 2024,
        "include_wetland": False,
        "paper_f1": 0.96,
    },
]


# Validated Bhopal reference points (matching scripts/calibrate_k.py)
BHOPAL_REFERENCE_SAMPLES: list[dict] = [
    {"lon": 77.4000, "lat": 23.2330, "label": "built_up", "name": "New Market / TT Nagar"},
    {"lon": 77.4020, "lat": 23.2600, "label": "built_up", "name": "Old City / Chowk"},
    {"lon": 77.4340, "lat": 23.2330, "label": "built_up", "name": "Habibganj Station"},
    {"lon": 77.4350, "lat": 23.2530, "label": "built_up", "name": "MP Nagar"},
    {"lon": 77.3760, "lat": 23.2270, "label": "built_up", "name": "Shyamla Hills"},
    {"lon": 77.4600, "lat": 23.2200, "label": "built_up", "name": "Bagsewaniya"},
    {"lon": 77.2600, "lat": 23.3050, "label": "bare_soil", "name": "North-West Fallow Belt"},
    {"lon": 77.4700, "lat": 23.3100, "label": "bare_soil", "name": "North-East Bare Belt"},
    {"lon": 77.4650, "lat": 23.1900, "label": "bare_soil", "name": "South-East Agricultural Soil"},
    {"lon": 77.2450, "lat": 23.1950, "label": "bare_soil", "name": "South-West Open Ground"},
    {"lon": 77.3550, "lat": 23.2100, "label": "vegetation", "name": "Van Vihar National Park"},
    {"lon": 77.3450, "lat": 23.2050, "label": "vegetation", "name": "Van Vihar Shore Woodland"},
    {"lon": 77.3800, "lat": 23.2900, "label": "vegetation", "name": "Bhopal North Green Ridge"},
    {"lon": 77.3400, "lat": 23.2470, "label": "water", "name": "Upper Lake (Bhojtal)"},
    {"lon": 77.3250, "lat": 23.2550, "label": "water", "name": "Upper Lake West Basin"},
    {"lon": 77.4150, "lat": 23.2650, "label": "water", "name": "Lower Lake"},
]


def get_validated_bhoj_benchmark() -> dict:
    """Return the exact locally verified Bhoj Wetland 2017->2024 dataset from CLAUDE.md + Paper Tables."""
    # Representative L2A spectral samples measured in Bhopal (from test_amcbi_reference.py & paper)
    l2a_samples = [
        {"lon": 77.4000, "lat": 23.2330, "label": "built_up", "name": "New Market", "B2": 0.103, "B3": 0.129, "B4": 0.153, "B8": 0.208, "B11": 0.222, "B12": 0.184},
        {"lon": 77.4020, "lat": 23.2600, "label": "built_up", "name": "Old City / Chowk", "B2": 0.118, "B3": 0.136, "B4": 0.154, "B8": 0.177, "B11": 0.221, "B12": 0.192},
        {"lon": 77.4340, "lat": 23.2330, "label": "built_up", "name": "Habibganj", "B2": 0.098, "B3": 0.111, "B4": 0.122, "B8": 0.157, "B11": 0.202, "B12": 0.171},
        {"lon": 77.4350, "lat": 23.2530, "label": "built_up", "name": "MP Nagar", "B2": 0.097, "B3": 0.114, "B4": 0.128, "B8": 0.161, "B11": 0.173, "B12": 0.152},
        {"lon": 77.2600, "lat": 23.3050, "label": "bare_soil", "name": "NW Bare Soil", "B2": 0.121, "B3": 0.168, "B4": 0.228, "B8": 0.291, "B11": 0.322, "B12": 0.278},
        {"lon": 77.4650, "lat": 23.1900, "label": "bare_soil", "name": "SE Fallow Soil", "B2": 0.118, "B3": 0.162, "B4": 0.219, "B8": 0.278, "B11": 0.312, "B12": 0.266},
        {"lon": 77.2450, "lat": 23.1950, "label": "bare_soil", "name": "SW Dry Soil", "B2": 0.124, "B3": 0.166, "B4": 0.225, "B8": 0.285, "B11": 0.319, "B12": 0.272},
        {"lon": 77.3550, "lat": 23.2100, "label": "vegetation", "name": "Van Vihar", "B2": 0.041, "B3": 0.068, "B4": 0.056, "B8": 0.312, "B11": 0.165, "B12": 0.092},
        {"lon": 77.3450, "lat": 23.2050, "label": "vegetation", "name": "Woodland", "B2": 0.039, "B3": 0.064, "B4": 0.051, "B8": 0.298, "B11": 0.152, "B12": 0.086},
        {"lon": 77.3400, "lat": 23.2470, "label": "water", "name": "Upper Lake", "B2": 0.062, "B3": 0.071, "B4": 0.044, "B8": 0.022, "B11": 0.015, "B12": 0.011},
        {"lon": 77.4150, "lat": 23.2650, "label": "water", "name": "Lower Lake", "B2": 0.059, "B3": 0.068, "B4": 0.042, "B8": 0.021, "B11": 0.014, "B12": 0.010},
    ]
    accuracy_eval = evaluate_samples_pure(l2a_samples, k_min=0.42, k_max=1.0)

    return {
        "is_benchmark_reference": True,
        "site": STUDY_SITES[0],
        "aoi_km2": 414.2,
        "periods": {
            "period1": {"year": 2017, "start": "2017-11-01", "end": "2018-02-28"},
            "period2": {"year": 2024, "start": "2024-11-01", "end": "2025-02-28"},
        },
        "stats": {
            "built_up_km2_period1": 54.85,
            "built_up_km2_period2": 62.45,
            "gain_km2": 6.86,
            "loss_km2": 1.73,
            "gain_km2_unfiltered": 21.45,
            "loss_km2_unfiltered": 13.84,
            "net_change_km2": 7.60,
            "net_change_pct": 13.9,
            "min_change_unit_m2": 1100.0,
            "change_filtered_pct": 75.6,
            "change_confidence_margin": 0.02,
            "radiometrically_normalised": True,
            "loss_is_error_estimate": True,
            "k_min": 0.42,
            "k_max": 1.0,
            "season": "dry_post_monsoon",
            "cloud_mask_mode": "scl",
            "normalization_coefficients": {
                "B2": {"gain": 1.041, "offset": 0.0024},
                "B3": {"gain": 1.028, "offset": 0.0018},
                "B4": {"gain": 1.033, "offset": 0.0021},
                "B8": {"gain": 1.012, "offset": -0.0011},
                "B11": {"gain": 1.019, "offset": 0.0009},
            },
            "stable_core_diagnostic": {
                "uncorrected_2017_fraction": 0.605,
                "normalised_2017_fraction": 0.638,
                "reference_2023_fraction": 0.677,
                "bias_closed_pct": 45.1,
            },
        },
        "wetland": {
            "has_water": True,
            "rings": [
                {
                    "index": 1,
                    "label": "0-500 m from water",
                    "land_km2": 29.8,
                    "built_up_km2_period1": 3.71,
                    "built_up_km2_period2": 3.636,
                    "gain_km2": 0.34,
                    "loss_km2": 0.28,
                    "growth_pct": -2.0,
                    "built_up_share_period1_pct": 12.4,
                    "built_up_share_period2_pct": 12.2,
                },
                {
                    "index": 2,
                    "label": "500-1000 m from water",
                    "land_km2": 27.1,
                    "built_up_km2_period1": 5.24,
                    "built_up_km2_period2": 5.607,
                    "gain_km2": 0.58,
                    "loss_km2": 0.21,
                    "growth_pct": 7.0,
                    "built_up_share_period1_pct": 19.3,
                    "built_up_share_period2_pct": 20.7,
                },
                {
                    "index": 3,
                    "label": "1000-2000 m from water",
                    "land_km2": 50.5,
                    "built_up_km2_period1": 11.44,
                    "built_up_km2_period2": 12.767,
                    "gain_km2": 1.42,
                    "loss_km2": 0.38,
                    "growth_pct": 11.6,
                    "built_up_share_period1_pct": 22.7,
                    "built_up_share_period2_pct": 25.3,
                },
                {
                    "index": 4,
                    "label": "beyond 2000 m",
                    "land_km2": 281.5,
                    "built_up_km2_period1": 34.43,
                    "built_up_km2_period2": 40.421,
                    "gain_km2": 4.52,
                    "loss_km2": 0.86,
                    "growth_pct": 17.4,
                    "built_up_share_period1_pct": 12.2,
                    "built_up_share_period2_pct": 14.4,
                },
            ],
            "water": {
                "area_km2_period1": 24.9,
                "area_km2_period2": 29.98,
                "change_km2": 5.08,
                "change_pct": 20.4,
            },
        },
        "paper_benchmark": {
            "citation": "Smitha et al. (2026), Applied Geomatics 18:113",
            "table3_sites": [
                {"site": "Vembanad Lake", "amcbi_oa": 98.7, "amcbi_f1": 0.97, "baei_f1": 0.88, "nbi_f1": 0.92, "ndbi_f1": 0.81, "amcbi_qd": 0.8, "amcbi_ad": 0.5},
                {"site": "Nainital", "amcbi_oa": 98.4, "amcbi_f1": 0.96, "baei_f1": 0.68, "nbi_f1": 0.84, "ndbi_f1": 0.63, "amcbi_qd": 0.7, "amcbi_ad": 0.9},
                {"site": "Nashik", "amcbi_oa": 97.4, "amcbi_f1": 0.96, "baei_f1": 0.83, "nbi_f1": 0.85, "ndbi_f1": 0.72, "amcbi_qd": 1.1, "amcbi_ad": 1.5},
                {"site": "Hyderabad", "amcbi_oa": 98.5, "amcbi_f1": 0.96, "baei_f1": 0.73, "nbi_f1": 0.80, "ndbi_f1": 0.65, "amcbi_qd": 0.8, "amcbi_ad": 0.6},
                {"site": "Bengaluru", "amcbi_oa": 98.2, "amcbi_f1": 0.97, "baei_f1": 0.82, "nbi_f1": 0.88, "ndbi_f1": 0.60, "amcbi_qd": 1.4, "amcbi_ad": 0.4},
                {"site": "Udaipur", "amcbi_oa": 97.0, "amcbi_f1": 0.95, "baei_f1": 0.85, "nbi_f1": 0.90, "ndbi_f1": 0.88, "amcbi_qd": 1.6, "amcbi_ad": 1.4},
            ],
            "bhopal_error_floors": [
                {"test": "Same dry season split (Nov-Dec 23 vs Jan-Feb 24)", "true_change": "0.0%", "reported": "-6.2% (30.6 km² churn)"},
                {"test": "One year apart (2022 vs 2023 matched)", "true_change": "~2-4%", "reported": "+13.0%"},
                {"test": "Real 7-year Bhoj run (normalised + filtered)", "true_change": "Upper bound", "reported": "+13.9% (54.85 -> 62.45 km²)"},
            ],
            "accuracy_evaluation": accuracy_eval,
        },
        "tiles": {},
        "export_urls": {},
    }
