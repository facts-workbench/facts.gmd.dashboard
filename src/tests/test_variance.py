from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from src.components import (
    VARIANCE_COMPONENT_COLORS,
    VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL,
    VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL,
)
from src.config import VariancePlotConfig
from src.plotting import plot_variance_decomposition
from src.processing import load_variance_results, variance_decomposition
from src.validation import (
    LOCAL_VARIANCE_VALIDATION_COLUMNS,
    VARIANCE_VALIDATION_COLUMNS,
    local_variance_validation_table,
    variance_validation_rows,
)


def write_component(output_dir, scenario, pattern, location_id, samples):
    path = output_dir / f"coupling.{scenario}.{pattern}_localsl.nc"
    dataset = xr.Dataset(
        {
            "sea_level_change": (
                ("samples", "years", "locations"),
                np.asarray(samples, dtype=float)[:, :, None],
            ),
            "years": ("years", np.array([2050, 2100])),
            "locations": ("locations", np.array([location_id])),
        }
    )
    dataset.to_netcdf(path)


class VarianceProcessingTests(unittest.TestCase):
    def test_decomposition_matches_hand_checked_native_mm_values(self):
        samples = {
            "AIS": np.array([[0.0, 0.0], [3000.0, 6000.0], [6000.0, 12000.0]]),
            "GrIS": np.array([[0.0, 0.0], [1000.0, 2000.0], [2000.0, 4000.0]]),
        }

        variances, fractions = variance_decomposition(samples)

        np.testing.assert_allclose(variances["AIS"], [6.0, 24.0])
        np.testing.assert_allclose(variances["GrIS"], [2.0 / 3.0, 8.0 / 3.0])
        np.testing.assert_allclose(fractions["AIS"], [9.0 / 16.0, 9.0 / 16.0])
        np.testing.assert_allclose(fractions["GrIS"], [1.0 / 16.0, 1.0 / 16.0])

    def test_loader_sums_ais_pieces_and_uses_each_scenarios_location_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output_dirs = {}
            location_ids = {"scenario-a": 101, "scenario-b": 202}
            wais = [[0, 0], [1000, 2000], [2000, 4000]]
            eais = [[0, 0], [2000, 4000], [4000, 8000]]
            gris = [[0, 0], [1000, 2000], [2000, 4000]]

            for scenario, location_id in location_ids.items():
                output_dir = root / scenario / "output"
                output_dir.mkdir(parents=True)
                output_dirs[scenario] = output_dir
                write_component(output_dir, scenario, "wais", location_id, wais)
                write_component(output_dir, scenario, "eais", location_id, eais)
                write_component(output_dir, scenario, "gris", location_id, gris)

            config = VariancePlotConfig(
                scenarios=("scenario-a", "scenario-b"),
                workflows=("wf1f",),
                year_range=(2050, 2100),
                colors=VARIANCE_COMPONENT_COLORS,
            )
            workflow_components = {
                "wf1f": {
                    "AIS": ("wais", "eais"),
                    "GrIS": "gris",
                }
            }

            results = load_variance_results(
                output_dirs,
                workflow_components,
                config,
                scale="local",
                location_ids=location_ids,
            )

            for scenario in config.scenarios:
                entry = results[scenario]["wf1f"]
                np.testing.assert_array_equal(entry["years"], [2050, 2100])
                np.testing.assert_allclose(entry["variance"]["AIS"], [6.0, 24.0])
                np.testing.assert_allclose(
                    entry["variance"]["GrIS"],
                    [2.0 / 3.0, 8.0 / 3.0],
                )


class VarianceConfigurationTests(unittest.TestCase):
    def test_component_maps_preserve_stack_order_and_local_wais_eais_merge(self):
        self.assertEqual(
            tuple(VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL["wf1f"]),
            ("AIS", "GrIS", "Glaciers", "LWS", "TE"),
        )
        self.assertEqual(
            tuple(VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL["wf1f"]),
            ("AIS", "GrIS", "Glaciers", "LWS", "SD", "VLM"),
        )
        self.assertEqual(
            VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL["wf1f"]["AIS"],
            (
                "ar5AIS.ipccar5.icesheets_WAIS",
                "ar5AIS.ipccar5.icesheets_EAIS",
            ),
        )


class VariancePlotAndValidationTests(unittest.TestCase):
    def setUp(self):
        self.config = VariancePlotConfig(
            scenarios=("ssp126", "ssp585"),
            workflows=("wf1f",),
            components=("AIS", "GrIS"),
            year_range=(2050, 2100),
            colors=VARIANCE_COMPONENT_COLORS,
        )
        self.results = {
            scenario: {
                "wf1f": {
                    "years": np.array([2050, 2100]),
                    "variance": {
                        "AIS": np.array([1.0, 2.0]),
                        "GrIS": np.array([3.0, 4.0]),
                    },
                    "fraction": {
                        "AIS": np.array([0.25, 0.30]),
                        "GrIS": np.array([0.50, 0.45]),
                    },
                }
            }
            for scenario in self.config.scenarios
        }

    def test_plot_uses_scenario_titles_and_component_order(self):
        figure = plot_variance_decomposition(self.results, self.config)

        try:
            self.assertEqual(len(figure.axes), 2)
            self.assertEqual(figure.axes[0].get_title(), "SSP1-2.6")
            self.assertEqual(figure.axes[1].get_title(), "SSP5-8.5")
            self.assertEqual(
                [text.get_text() for text in figure.axes[0].get_legend().get_texts()],
                ["AIS", "GrIS"],
            )
        finally:
            plt.close(figure)

    def test_local_validation_uses_each_scenarios_psmsl_id(self):
        location_results = [
            (
                "Mumbai",
                {"ssp126": 43, "ssp585": 9043},
                self.results,
            )
        ]

        with redirect_stdout(io.StringIO()):
            rows = local_variance_validation_table(
                location_results,
                self.config,
                years=[2100],
            )

        self.assertEqual(
            [(row[2], row[1]) for row in rows],
            [
                ("ssp126", 43),
                ("ssp126", 43),
                ("ssp585", 9043),
                ("ssp585", 9043),
            ],
        )
        self.assertEqual(
            VARIANCE_VALIDATION_COLUMNS,
            (
                "scenario",
                "workflow",
                "component",
                "year",
                "variance_m2",
                "fraction",
            ),
        )
        self.assertEqual(
            LOCAL_VARIANCE_VALIDATION_COLUMNS,
            ("station", "psmsl_id", *VARIANCE_VALIDATION_COLUMNS),
        )

        rows_without_location = variance_validation_rows(
            self.results,
            self.config,
            years=[2100],
        )
        self.assertEqual(len(rows_without_location), 4)


if __name__ == "__main__":
    unittest.main()
