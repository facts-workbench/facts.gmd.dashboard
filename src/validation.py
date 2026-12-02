"""The numbers behind a figure, printed underneath it.

Works on either result shape, so one call sits under any figure:

    results[scenario][component][module] = (years, pct)   components
    results[scenario][workflow]          = (years, pct)   workflow totals
"""

import numpy as np

from .processing import to_units


VARIANCE_VALIDATION_COLUMNS = (
    "scenario",
    "workflow",
    "component",
    "year",
    "variance_m2",
    "fraction",
)

LOCAL_VARIANCE_VALIDATION_COLUMNS = (
    "station",
    "psmsl_id",
    *VARIANCE_VALIDATION_COLUMNS,
)


def validation_rows(results, config, years=None):
    """One row per series per year, in config.units.

    Rows are (scenario, group, item, year, {percentile: value}), where
    group is the component or workflow and item the module, empty for
    workflow totals. years restricts the report; the default is every
    year in config.year_range.
    """
    results = to_units(results, config.unit_scale)
    rows = []

    for scenario in config.scenarios:
        for group, entry in results[scenario].items():

            # A tuple is a workflow total, a dict is modules under a component.
            members = {"": entry} if isinstance(entry, tuple) else entry

            for item, (series_years, pct) in members.items():

                wanted = (
                    np.isin(series_years, list(years))
                    if years is not None
                    else (
                        (series_years >= config.year_range[0])
                        & (series_years <= config.year_range[1])
                    )
                )

                for index in np.flatnonzero(wanted):
                    rows.append((
                        scenario,
                        group,
                        item,
                        int(series_years[index]),
                        {
                            percentile: float(pct[percentile][index])
                            for percentile in config.percentiles
                        },
                    ))

    return rows


def validation_export_rows(results, config, years=None, location=None):
    """Flatten contribution values into rows suitable for a workbook."""
    columns = (
        "scenario",
        "panel",
        "module",
        "year",
        *(f"p{percentile}" for percentile in config.percentiles),
    )
    rows = []

    for scenario, group, item, year, values in validation_rows(
        results, config, years
    ):
        row = (
            scenario,
            group,
            item,
            year,
            *(float(values[percentile]) for percentile in config.percentiles),
        )
        rows.append((*location, *row) if location is not None else row)

    if location is not None:
        columns = ("station", "psmsl_id", *columns)

    return rows, columns


def validation_table(results, config, title=None, years=None):
    """Print the values a figure draws.

    Takes the same results and config the plotting function got, so the
    table reports what was actually plotted. years=[2050, 2100] restricts
    it; the default is every year in config.year_range.
    """
    rows = validation_rows(results, config, years)

    if title:
        print(title)

    print(
        f"{config.ylabel}, percentiles "
        f"{', '.join(str(p) for p in config.percentiles)}"
    )

    has_item = any(item for _, _, item, _, _ in rows)

    header = (
        f"{'scenario':<10}{'panel':<11}"
        + (f"{'module':<13}" if has_item else "")
        + f"{'year':>6}"
        + "".join(f"{'p' + str(p):>9}" for p in config.percentiles)
    )

    print(header)
    print("-" * len(header))

    previous = None

    for scenario, group, item, year, values in rows:

        # Blank line between series, so one curve's years read as a block.
        current = (scenario, group, item)
        if previous is not None and current != previous:
            print()
        previous = current

        print(
            f"{scenario:<10}{group:<11}"
            + (f"{item:<13}" if has_item else "")
            + f"{year:>6}"
            + "".join(f"{values[p]:>9.3f}" for p in config.percentiles)
        )

    print()


def variance_validation_rows(results, config, years=None):
    """One row per variance component and selected year."""
    rows = []

    for scenario in config.scenarios:
        for workflow in config.workflows:
            entry = results[scenario][workflow]
            components = config.components or tuple(entry["fraction"])
            wanted = (
                np.isin(entry["years"], list(years))
                if years is not None
                else (
                    (entry["years"] >= config.year_range[0])
                    & (entry["years"] <= config.year_range[1])
                )
            )

            for component in components:
                for index in np.flatnonzero(wanted):
                    rows.append((
                        scenario,
                        workflow,
                        component,
                        int(entry["years"][index]),
                        float(entry["variance"][component][index]),
                        float(entry["fraction"][component][index]),
                    ))

    return rows


def variance_validation_table(results, config, title=None, years=None):
    """Print and return the values behind a variance figure."""
    rows = variance_validation_rows(results, config, years)

    if title:
        print(title)

    header = (
        f"{'scenario':<10}{'workflow':<10}{'component':<12}{'year':>6}"
        f"{'variance_m2':>15}{'fraction':>12}"
    )
    print(header)
    print("-" * len(header))

    for row in rows:
        print(
            f"{row[0]:<10}{row[1]:<10}{row[2]:<12}{row[3]:>6}"
            f"{row[4]:>15.6f}{row[5]:>12.6f}"
        )

    return rows


def local_variance_validation_rows(location_results, config, years=None):
    """variance_validation_rows for several stations, each row led by the
    station name and that scenario's PSMSL ID.

    location_results holds (station, {scenario: PSMSL ID}, results)
    triples. IDs are per scenario because each run resolves the station
    in its own location.lst.
    """
    return [
        (station, int(location_ids[row[0]]), *row)
        for station, location_ids, results in location_results
        for row in variance_validation_rows(results, config, years)
    ]


def local_variance_validation_table(
    location_results,
    config,
    title=None,
    years=None,
):
    """Print and return variance rows with scenario-specific station IDs."""
    rows = local_variance_validation_rows(location_results, config, years)

    if title:
        print(title)

    header = (
        f"{'station':<24}{'psmsl_id':>10}{'scenario':>12}{'workflow':>10}"
        f"{'component':>12}{'year':>6}{'variance_m2':>15}{'fraction':>12}"
    )
    print(header)
    print("-" * len(header))

    for row in rows:
        print(
            f"{row[0]:<24}{row[1]:>10}{row[2]:>12}{row[3]:>10}"
            f"{row[4]:>12}{row[5]:>6}{row[6]:>15.6f}{row[7]:>12.6f}"
        )

    return rows
