import unittest

import numpy as np

from src.config import PlotConfig
from src.validation import validation_export_rows


class ValidationExportTests(unittest.TestCase):
    def test_component_rows_keep_percentile_order_and_location_metadata(self):
        config = PlotConfig(
            scenarios=("ssp126",),
            percentiles=(5, 50, 95),
            year_range=(2020, 2100),
        )
        results = {
            "ssp126": {
                "AIS": {
                    "larmip": (
                        np.array([2050, 2100]),
                        {
                            5: np.array([0.1, 0.2]),
                            50: np.array([0.3, 0.4]),
                            95: np.array([0.5, 0.6]),
                        },
                    )
                }
            }
        }

        rows, columns = validation_export_rows(
            results,
            config,
            years=[2100],
            location=("Mumbai", 43),
        )

        self.assertEqual(
            columns,
            (
                "station",
                "psmsl_id",
                "scenario",
                "panel",
                "module",
                "year",
                "p5",
                "p50",
                "p95",
            ),
        )
        self.assertEqual(
            rows,
            [("Mumbai", 43, "ssp126", "AIS", "larmip", 2100, 0.2, 0.4, 0.6)],
        )


if __name__ == "__main__":
    unittest.main()
