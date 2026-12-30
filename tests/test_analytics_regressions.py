from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from analytics.anomalies import detect_approval_anomalies
from analytics.distribution import gaussian_kde_np
from filters.periods import _anchor_for_shift
from analytics.period_comparison import _comparison_windows, calculate_period_comparison


class PeriodRegressionTests(unittest.TestCase):
    def test_year_shift_from_leap_day_clamps_to_february_end(self):
        anchor = pd.Timestamp("2024-02-29")
        shifted = _anchor_for_shift("year", anchor, 1)
        self.assertEqual(shifted, pd.Timestamp("2023-02-28"))

    def test_backward_year_shift_from_leap_day_is_valid(self):
        anchor = pd.Timestamp("2024-02-29")
        shifted = _anchor_for_shift("year", anchor, -1)
        self.assertEqual(shifted, pd.Timestamp("2025-02-28"))


class DistributionRegressionTests(unittest.TestCase):
    def test_chunked_kde_matches_direct_gaussian_sum(self):
        data = np.array([-1.0, 0.0, 1.0, 2.0])
        grid = np.linspace(-2.0, 3.0, 17)
        bandwidth = 0.7

        actual = gaussian_kde_np.__wrapped__(data, grid, bandwidth)
        u = (grid[:, None] - data[None, :]) / bandwidth
        expected = np.exp(-0.5 * u * u).sum(axis=1) / (
            len(data) * bandwidth * np.sqrt(2 * np.pi)
        )
        np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)


class ApprovalAnomalyTests(unittest.TestCase):
    def test_detects_single_material_approval_rate_drop(self):
        dates = pd.date_range("2026-11-01", periods=30, freq="D")
        approved = np.full(30, 90.0)
        rejected = np.full(30, 10.0)
        approved[14] = 50.0
        rejected[14] = 50.0
        frame = pd.DataFrame(
            {
                "date": dates,
                "operation": "Тотал",
                "sum_true": approved,
                "sum_false": rejected,
                "has_data": True,
            }
        )

        result = detect_approval_anomalies.__wrapped__(
            frame, window=14, threshold=3.0, min_decisions=20
        )
        flagged = result[result["is_anomaly"]]
        self.assertIn(pd.Timestamp("2026-11-15"), set(flagged["date"]))




class PeriodComparisonTests(unittest.TestCase):
    def test_partial_quarter_compares_equal_elapsed_days(self):
        previous, year = _comparison_windows(
            pd.Timestamp("2026-10-01"),
            pd.Timestamp("2026-12-30"),
            "quarter",
            pd.Timestamp("2026-12-31"),
        )
        self.assertEqual(previous, (pd.Timestamp("2026-07-01"), pd.Timestamp("2026-09-29")))
        self.assertEqual(year, (pd.Timestamp("2025-10-01"), pd.Timestamp("2025-12-30")))

    def test_completed_quarter_compares_full_previous_quarter(self):
        previous, _ = _comparison_windows(
            pd.Timestamp("2026-04-01"),
            pd.Timestamp("2026-06-30"),
            "quarter",
            pd.Timestamp("2026-06-30"),
        )
        self.assertEqual(previous, (pd.Timestamp("2026-01-01"), pd.Timestamp("2026-03-31")))

    def test_custom_range_uses_equal_length_immediately_previous_range(self):
        previous, year = _comparison_windows(
            pd.Timestamp("2026-12-01"),
            pd.Timestamp("2026-12-14"),
            "custom",
            custom=True,
        )
        self.assertEqual(previous, (pd.Timestamp("2026-11-17"), pd.Timestamp("2026-11-30")))
        self.assertEqual(year, (pd.Timestamp("2025-12-01"), pd.Timestamp("2025-12-14")))

    def test_comparison_sums_selected_operations_and_excludes_total(self):
        dates = pd.to_datetime([
            "2026-12-01", "2026-12-01",
            "2026-11-30", "2026-11-30",
            "2025-12-01", "2025-12-01",
        ])
        frame = pd.DataFrame({
            "date": dates,
            "operation": ["Операція А", "Операція Б"] * 3,
            "value": [100.0, 50.0, 40.0, 60.0, 75.0, 75.0],
            "has_data": [True] * 6,
        })
        # Total rows must not be included when a specific operation set is selected.
        total_rows = pd.DataFrame({
            "date": pd.to_datetime(["2026-12-01", "2026-11-30", "2025-12-01"]),
            "operation": ["Тотал"] * 3,
            "value": [9999.0] * 3,
            "has_data": [True] * 3,
        })
        frame = pd.concat([frame, total_rows], ignore_index=True)

        result = calculate_period_comparison(
            frame,
            pd.Timestamp("2026-12-01"),
            pd.Timestamp("2026-12-01"),
            period_type="custom",
            custom=True,
            operation_names=["Операція А", "Операція Б"],
        )
        self.assertAlmostEqual(result["previous_delta_pct"], 50.0)
        self.assertAlmostEqual(result["year_delta_pct"], 0.0)
        self.assertIn("вибраними операціями (2)", result["help"])

    def test_comparison_uses_only_rows_marked_as_data(self):
        dates = pd.to_datetime([
            "2026-12-01", "2026-12-02", "2026-11-29",
            "2025-12-01", "2025-12-02"
        ])
        frame = pd.DataFrame({
            "date": dates,
            "operation": ["Тотал"] * 5,
            "value": [120.0, 80.0, 120.0, 100.0, 100.0],
            "has_data": [True, False, True, True, True],
        })
        result = calculate_period_comparison(
            frame,
            pd.Timestamp("2026-12-01"),
            pd.Timestamp("2026-12-02"),
            period_type="custom",
            custom=True,
        )
        self.assertEqual(result["previous_delta_pct"], 0.0)
        self.assertEqual(result["year_delta_pct"], -40.0)


if __name__ == "__main__":
    unittest.main()
