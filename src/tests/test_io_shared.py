from pathlib import Path
import tempfile
import unittest

import numpy as np
import xarray as xr

from src.io import (
    load_component,
    load_component_mm,
    read_location_list,
    resolve_location,
    resolve_location_by_scenario,
    resolve_locations,
    station_slug,
)


class SharedLocationTests(unittest.TestCase):
    def test_location_helpers_preserve_names_and_scenario_specific_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output_dirs = {}

            for scenario, run_name, station_name, station_id in (
                ("scenario-a", "run-a", "SPLIT - GRADSKA_LUKA", 101),
                ("scenario-b", "run-b", "Split - Gradska Luka", 202),
            ):
                run_dir = root / run_name
                (run_dir / "output").mkdir(parents=True)
                (run_dir / "location.lst").write_text(
                    f"{station_name}\t{station_id}\t43.5\t16.4\n"
                )
                output_dirs[scenario] = run_dir / "output"

            first_list = root / "run-a" / "location.lst"

            self.assertEqual(
                read_location_list(first_list),
                [("SPLIT - GRADSKA_LUKA", 101)],
            )
            self.assertEqual(
                resolve_location(first_list, "split - gradska luka"),
                ("SPLIT - GRADSKA_LUKA", 101),
            )
            self.assertEqual(
                resolve_locations(first_list, ["SPLIT_-_GRADSKA_LUKA", 101]),
                [
                    ("SPLIT - GRADSKA_LUKA", 101),
                    ("SPLIT - GRADSKA_LUKA", 101),
                ],
            )

            station, location_ids = resolve_location_by_scenario(
                output_dirs,
                ("scenario-a", "scenario-b"),
                "split - gradska luka",
            )

            self.assertEqual(station, "Split - Gradska Luka")
            self.assertEqual(location_ids, {"scenario-a": 101, "scenario-b": 202})
            self.assertEqual(station_slug(station), "SPLIT_GRADSKA_LUKA")


class ComponentLoadingTests(unittest.TestCase):
    def test_native_and_metre_loaders_share_selection_without_rescaling_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "component.nc"
            native_samples = np.array(
                [
                    [[1000.0], [2000.0]],
                    [[3000.0], [4000.0]],
                ]
            )
            dataset = xr.Dataset(
                {
                    "sea_level_change": (
                        ("samples", "years", "locations"),
                        native_samples,
                    ),
                    "years": ("years", np.array([2050, 2100])),
                    "locations": ("locations", np.array([43])),
                }
            )
            dataset.to_netcdf(path)

            native_years, loaded_native = load_component_mm(path, 43)
            metre_years, loaded_metres = load_component(path, 43)

            np.testing.assert_array_equal(native_years, [2050, 2100])
            np.testing.assert_array_equal(metre_years, native_years)
            np.testing.assert_array_equal(loaded_native, native_samples[:, :, 0])
            np.testing.assert_array_equal(loaded_metres, loaded_native / 1000.0)


if __name__ == "__main__":
    unittest.main()
