from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from analytics.anomalies import detect_approval_anomalies
from analytics.distribution import gaussian_kde_np
from filters.periods import _anchor_for_shift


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


if __name__ == "__main__":
    unittest.main()
