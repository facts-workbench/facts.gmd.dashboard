"""Locating and reading FACTS NetCDF output."""

import os
from pathlib import Path
import re

import numpy as np
import xarray as xr


def find_component_nc(output_dir, pattern, scale="global"):
    """The one file in output_dir matching a module's filename pattern.

    pattern="larmip.larmip.AIS", scale="global" matches
    coupling.<scenario>.larmip.larmip.AIS_globalsl.nc. The lookbehind
    stops "AIS" also matching the sibling AIS_WAIS / AIS_EAIS files.
    """
    output_dir = Path(output_dir)
    suffix = f"_{scale}sl.nc"
    regex = re.compile(rf"(?<![A-Za-z]){re.escape(pattern)}{re.escape(suffix)}$")

    matches = [
        path for path in output_dir.glob("*.nc") if regex.search(path.name)
    ]

    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly 1 file for pattern={pattern!r} ({scale}), "
            f"found {len(matches)}: {matches}"
        )

    return matches[0]


def find_total_nc(output_dir, workflow, scale="global"):
    """FACTS's pre-summed total file for one workflow.

    Globbed rather than built by name, so the scenario prefix does not
    have to be passed in and spelled as it appears on disk.
    """
    output_dir = Path(output_dir)
    matches = list(output_dir.glob(f"*total.workflow.{workflow}.{scale}.nc"))

    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly 1 total file for workflow={workflow!r} "
            f"({scale}), found {len(matches)}: {matches}"
        )

    return matches[0]


def _read_component(path, loc_id):
    """Read one location without changing the file's native units."""
    path = Path(path)

    with xr.open_dataset(path) as ds:
        location_indices = np.where(ds["locations"].values == loc_id)[0]

        if len(location_indices) != 1:
            raise ValueError(
                f"Expected exactly one location {loc_id} in {path}, "
                f"found {len(location_indices)}."
            )

        loc_idx = int(location_indices[0])
        years = ds["years"].values.copy()
        samples = ds["sea_level_change"][:, :, loc_idx].values.copy()

    return years, samples


def load_component_mm(path, loc_id=-1):
    """Sea-level samples in native FACTS millimetres."""
    return _read_component(path, loc_id)


def load_component(path, loc_id=-1):
    """Sea-level samples for one location, in metres.

    Returns (years, samples) with samples shaped (samples, years).
    loc_id -1 is the global mean, as FACTS stores it.
    """
    years, samples = _read_component(path, loc_id)

    return years, samples / 1000.0


def read_years(path):
    """The years a FACTS file covers, read without its samples."""
    with xr.open_dataset(path) as ds:
        return ds["years"].values.copy()


def read_location_list(path):
    """Read ``(station name, PSMSL ID)`` pairs from a location list."""
    rows = []

    with open(path) as location_file:
        for line in location_file:
            if not line.strip():
                continue

            parts = line.rstrip("\n").split("\t")

            if len(parts) < 2:
                parts = line.split()

            rows.append((parts[0].strip(), int(parts[1])))

    return rows


def discover_runs(root):
    """The runs one level under an experiment root, as three dicts.

    A run is an IMMEDIATE child of root holding output/*.nc. Nothing
    deeper is searched: .../exp.alt.emis works (its children are the
    coupling.ssp* runs), .../Facts-dashboard-sample-data does not (it
    holds several experiments). A leading "coupling." is dropped for the
    scenario name, being only the convention the SSP runs follow.

    Returns (runs, location_lists, stations), keyed by scenario in
    directory-name order:
        runs            output directory
        location_lists  the run's location.lst, which may not exist
        stations        [(station name, PSMSL ID)], empty without one
    """
    runs, location_lists, stations = {}, {}, {}

    for name in sorted(os.listdir(root)):
        run_dir = os.path.join(root, name)
        output_dir = os.path.join(run_dir, "output")

        if not os.path.isdir(output_dir) or not any(
            f.endswith(".nc") for f in os.listdir(output_dir)
        ):
            continue

        scenario = name.removeprefix("coupling.")
        location_lst = os.path.join(run_dir, "location.lst")

        runs[scenario] = output_dir
        location_lists[scenario] = location_lst
        stations[scenario] = (
            read_location_list(location_lst)
            if os.path.exists(location_lst)
            else []
        )

    return runs, location_lists, stations


def _canonical_station_name(name):
    return " ".join(str(name).strip().replace("_", " ").split()).casefold()


def _location_matches(entries, location):
    numeric = isinstance(location, int) or str(location).strip().isdigit()
    target = int(location) if numeric else _canonical_station_name(location)

    if numeric:
        return [entry for entry in entries if entry[1] == target]

    return [
        entry
        for entry in entries
        if _canonical_station_name(entry[0]) == target
    ]


def resolve_location(location_lst_path, location):
    """(station name, station ID) from either a name or a PSMSL ID.

    The ID alone does not say which station it is, so the name is looked
    back up and both are returned for the figure title. Name lookup is
    case-insensitive. IDs differ per experiment, so always resolve
    against the target experiment's own location.lst.
    """
    matches = _location_matches(read_location_list(location_lst_path), location)

    if matches:
        return matches[0]

    if isinstance(location, int) or str(location).strip().isdigit():
        raise ValueError(
            f"station ID {int(location)} not found in {location_lst_path}"
        )

    raise ValueError(f"{location!r} not found in {location_lst_path}")


def resolve_locations(location_lst_path, locations):
    """Resolve several station names or IDs against one location list."""
    return [resolve_location(location_lst_path, location) for location in locations]


def resolve_location_by_scenario(output_dirs, scenarios, location):
    """Resolve one station independently in every scenario's location list."""
    location_ids = {}
    station_name = None

    for scenario in scenarios:
        location_file = Path(output_dirs[scenario]).parent / "location.lst"
        matches = _location_matches(read_location_list(location_file), location)

        if not matches:
            raise ValueError(f"{location!r} not found in {location_file}")

        if len(matches) > 1:
            candidate_ids = ", ".join(str(row[1]) for row in matches)
            raise ValueError(
                f"{location!r} is ambiguous in {location_file}; "
                f"use a PSMSL ID: {candidate_ids}"
            )

        raw_name, location_ids[scenario] = matches[0]
        display_name = raw_name.replace("_", " ").title()

        if (
            station_name is not None
            and _canonical_station_name(display_name)
            != _canonical_station_name(station_name)
        ):
            raise ValueError(
                f"Location {location!r} resolves to different stations "
                "across scenarios"
            )

        station_name = display_name

    return station_name, location_ids


def station_slug(name):
    """Filesystem-safe station label used by local figure filenames."""
    safe_name = "".join(
        character if character.isascii() and character.isalnum() else " "
        for character in str(name).upper()
    )

    return "_".join(safe_name.split()) or "STATION"


def resolve_location_id(location_lst_path, location):
    """Station ID for a name or an ID."""
    return resolve_location(location_lst_path, location)[1]
