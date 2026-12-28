"""Tests for multi-index calculations, Otsu thresholding, Pontius disagreement,
spectral separability (SDI/BD/JM), and pixel transition diagnostics.
"""

from datetime import date
import math

import pytest

from app.services.accuracy import (
    compute_bhattacharyya,
    compute_confusion_metrics,
    compute_jeffries_matusita,
    compute_pearson_r,
    compute_sdi,
    evaluate_samples_pure,
)
from app.services.benchmarks import get_validated_bhoj_benchmark
from app.services.imagery import latest_complete_season_year, season_window
from app.services.indices import otsu_threshold_from_histogram, pure_python_indices
from app.services.inspector import classify_hysteresis_state, diagnose_transition


class TestPurePythonIndices:
    def test_built_up_and_bare_soil_separation_l2a(self):
        built = pure_python_indices(blue=0.103, green=0.129, red=0.153, nir=0.208, swir1=0.222, k_min=0.42, k_max=1.0)
        soil = pure_python_indices(blue=0.094, green=0.145, red=0.208, nir=0.279, swir1=0.342, k_min=0.42, k_max=1.0)

        assert built["amcbi"] > 0
        assert built["ndbi"] > 0
        # Bare soil tricks NDBI and AMCBI* (> 0), while AMCBI rejects it via k < 0.42
        assert soil["ndbi"] > 0
        assert soil["amcbi_star"] > 0
        assert soil["k"] < 0.42
        assert soil["amcbi"] < 0

    def test_zero_denominator_safety(self):
        res = pure_python_indices(0.0, 0.0, 0.0, 0.0, 0.0)
        assert all(isinstance(v, float) and not math.isnan(v) for v in res.values())

    def test_otsu_bimodal_histogram(self):
        hist = {
            "histogram": [50, 45, 5, 2, 40, 55],
            "bucketMeans": [0.05, 0.08, 0.12, 0.16, 0.25, 0.30],
        }
        thresh = otsu_threshold_from_histogram(hist, fallback=0.5)
        assert 0.10 < thresh < 0.22

    def test_otsu_fallback_on_empty(self):
        assert otsu_threshold_from_histogram({}, fallback=0.123) == 0.123


class TestSeparabilityAndPontiusMetrics:
    def test_sdi_bd_jm_monotonicity(self):
        close_a = [0.10, 0.12, 0.11]
        close_b = [0.13, 0.14, 0.15]
        far_b = [0.65, 0.68, 0.70]

        sdi_close = compute_sdi(close_a, close_b)
        sdi_far = compute_sdi(close_a, far_b)
        assert sdi_far > sdi_close > 0

        bd_close = compute_bhattacharyya(close_a, close_b)
        bd_far = compute_bhattacharyya(close_a, far_b)
        assert bd_far > bd_close > 0

        jm_far = compute_jeffries_matusita(bd_far, sqrt_scale=False)
        jm_sqrt_far = compute_jeffries_matusita(bd_far, sqrt_scale=True)
        assert 0.0 <= jm_far <= 2.0
        assert 0.0 <= jm_sqrt_far <= 1.4143

    def test_pearson_correlation_bounds(self):
        xs = [1.0, 2.0, 3.0, 4.0]
        assert compute_pearson_r(xs, [2.0, 4.0, 6.0, 8.0]) == 1.0
        assert compute_pearson_r(xs, [8.0, 6.0, 4.0, 2.0]) == -1.0

    def test_pontius_quantity_plus_allocation_equals_total_disagreement(self):
        y_true = [True, True, True, False, False, False, False, True]
        y_pred = [True, True, False, True, True, False, False, True]
        m = compute_confusion_metrics(y_true, y_pred)

        total_disagreement = 100.0 - m["overall_agreement_pct"]
        assert pytest.approx(total_disagreement, abs=0.05) == (
            m["quantity_disagreement_pct"] + m["allocation_disagreement_pct"]
        )
        assert m["tp"] == 3 and m["fp"] == 2 and m["fn"] == 1 and m["tn"] == 2

    def test_bhoj_benchmark_evaluation_gives_high_amcbi_f1(self):
        bench = get_validated_bhoj_benchmark()
        acc = bench["paper_benchmark"]["accuracy_evaluation"]
        assert acc["accuracy"]["AMCBI"]["f1_score"] >= 0.95
        assert acc["accuracy"]["AMCBI"]["overall_agreement_pct"] >= 95.0
        assert acc["separability"]["AMCBI"]["bare_soil"]["sdi"] > 1.0
        assert acc["calibration"]["separable"] is True
        assert 0.40 <= acc["calibration"]["suggested_k_min"] <= 0.46


class TestInspectorDiagnostics:
    def test_confident_gain_and_marginal_withheld(self):
        p1_non = pure_python_indices(0.05, 0.08, 0.07, 0.30, 0.16)
        p2_built = pure_python_indices(0.118, 0.136, 0.154, 0.177, 0.221)
        trans, _ = diagnose_transition(p1_non, p2_built, k_min=0.42, k_max=1.0, margin=0.02)
        assert trans == "confident_gain"

        # Standing building whose k drifted slightly below 0.42 (0.405 within 0.02 margin)
        p1_core = {"amcbi": 0.085, "amcbi_star": 0.085, "k": 0.50, "mndwi": -0.3, "ndvi": 0.1, "ndbi": 0.08}
        p2_drift = {"amcbi": -0.045, "amcbi_star": 0.045, "k": 0.405, "mndwi": -0.3, "ndvi": 0.1, "ndbi": 0.08}
        trans_drift, _ = diagnose_transition(p1_core, p2_drift, k_min=0.42, k_max=1.0, margin=0.02)
        assert trans_drift == "marginal_withheld"
        assert classify_hysteresis_state(0.045, 0.405, 0.02, 0.42, 1.0) == "marginal_boundary"


class TestSeasonWindows:
    def test_matched_season_windows(self):
        assert season_window(2020, "winter_peak") == ("2021-01-01", "2021-02-28")
        assert season_window(2023, "winter_peak") == ("2024-01-01", "2024-02-29")
        assert season_window(2022, "pre_monsoon") == ("2023-03-01", "2023-05-31")
        assert season_window(2022, "dry_extended") == ("2022-11-01", "2023-03-31")

    def test_latest_complete_season_year_boundaries(self):
        assert latest_complete_season_year("pre_monsoon", date(2026, 6, 1)) == 2025
        assert latest_complete_season_year("pre_monsoon", date(2026, 5, 31)) == 2024
        assert latest_complete_season_year("dry_extended", date(2026, 4, 1)) == 2025
        assert latest_complete_season_year("dry_extended", date(2026, 3, 15)) == 2024
