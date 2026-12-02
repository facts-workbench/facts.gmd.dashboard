"""Turning FACTS output files into percentile time series."""

import numpy as np

from .io import (
    find_component_nc,
    find_total_nc,
    load_component,
    load_component_mm,
    read_years,
)


def calculate_percentiles(samples, percentiles=(5, 17, 50, 83, 95)):
    """Percentiles across the sample dimension, as {percentile: series}."""
    values = np.percentile(samples, percentiles, axis=0)

    return {
        percentile: values[i] for i, percentile in enumerate(percentiles)
    }


def process_component(output_dir, pattern, percentiles=(5, 17, 50, 83, 95),
                      scale="global", loc_id=-1):
    """Find, load and take percentiles for one module."""
    path = find_component_nc(output_dir, pattern, scale)
    years, samples = load_component(path, loc_id)

    return years, calculate_percentiles(samples, percentiles)


def process_total(output_dir, workflow, percentiles=(5, 17, 50, 83, 95),
                  scale="global", loc_id=-1):
    """Find, load and take percentiles for one workflow total.

    FACTS writes the correctly-summed total per workflow, so there is
    nothing to reconstruct from the individual components here.
    """
    path = find_total_nc(output_dir, workflow, scale)
    years, samples = load_component(path, loc_id)

    return years, calculate_percentiles(samples, percentiles)


def load_results(output_dirs, component_files, scenarios,
                 percentiles=(5, 17, 50, 83, 95), scale="global", loc_id=-1):
    """results[scenario][component][module] = (years, percentiles).

    output_dirs maps a scenario to its output directory. One location at
    a time; to plot several stations, call this once per station.
    """
    results = {}

    for scenario in scenarios:
        if scenario not in output_dirs:
            raise KeyError(
                f"No output directory provided for scenario {scenario!r}"
            )

        output_dir = output_dirs[scenario]
        results[scenario] = {}

        for component, modules in component_files.items():
            results[scenario][component] = {}

            for module, pattern in modules.items():
                results[scenario][component][module] = process_component(
                    output_dir=output_dir,
                    pattern=pattern,
                    percentiles=percentiles,
                    scale=scale,
                    loc_id=loc_id,
                )

    return results


def load_workflow_results(output_dirs, workflows, scenarios,
                          percentiles=(5, 17, 50, 83, 95), scale="global",
                          loc_id=-1):
    """results[scenario][workflow] = (years, percentiles).

    Same one-location-at-a-time convention as load_results.
    """
    results = {}

    for scenario in scenarios:
        if scenario not in output_dirs:
            raise KeyError(
                f"No output directory provided for scenario {scenario!r}"
            )

        output_dir = output_dirs[scenario]
        results[scenario] = {}

        for workflow in workflows:
            results[scenario][workflow] = process_total(
                output_dir=output_dir,
                workflow=workflow,
                percentiles=percentiles,
                scale=scale,
                loc_id=loc_id,
            )

    return results


def to_units(results, factor):
    """Copy of a results dict with every series scaled from metres.

    factor is PlotConfig.unit_scale. Handles both result shapes, so the
    figures and the validation table convert the same way. Returns the
    original dict when factor is 1, since nothing changes.
    """
    if factor == 1.0:
        return results

    def scaled(entry):
        years, pct = entry

        return years, {level: values * factor for level, values in pct.items()}

    converted = {}

    for scenario, groups in results.items():
        converted[scenario] = {
            # A tuple is a workflow total, a dict is modules under a component.
            group: scaled(entry) if isinstance(entry, tuple) else {
                module: scaled(series) for module, series in entry.items()
            }
            for group, entry in groups.items()
        }

    return converted


def variance_decomposition(component_samples):
    """Component variances and their fractions of total variance.

    Input samples are in native FACTS millimetres. Reported variances are
    converted to square metres; fractions retain covariance effects from
    the summed total and therefore need not add to one.
    """
    stacked = np.stack(list(component_samples.values()), axis=1)
    total_variance = np.var(stacked.sum(axis=1), axis=0)
    raw_variances = {
        name: np.var(samples, axis=0)
        for name, samples in component_samples.items()
    }
    variances = {
        name: values / 1e6 for name, values in raw_variances.items()
    }
    fractions = {
        name: values / total_variance
        for name, values in raw_variances.items()
    }

    return variances, fractions


def variance_component_paths(output_dir, components, scale="global"):
    """{component: [files]} for one workflow's variance component table.

    A component named by several patterns (local wf1f AIS is WAIS plus
    EAIS) has several files, summed sample by sample when loaded.
    """
    return {
        component: [
            find_component_nc(output_dir, pattern, scale)
            for pattern in (
                (patterns,) if isinstance(patterns, str) else patterns
            )
        ]
        for component, patterns in components.items()
    }


def load_variance_results(
    output_dirs,
    workflow_components,
    config,
    scale="global",
    location_ids=-1,
):
    """Load the component samples behind a variance-decomposition figure."""
    results = {}
    cache = {}

    for scenario in config.scenarios:
        if scenario not in output_dirs:
            raise KeyError(f"No output directory configured for {scenario!r}")

        location_id = (
            location_ids[scenario]
            if isinstance(location_ids, dict)
            else location_ids
        )
        results[scenario] = {}

        for workflow in config.workflows:
            if workflow not in workflow_components:
                raise KeyError(f"No component definition for {workflow!r}")

            component_samples = {}
            selected_years = None

            for component, paths in variance_component_paths(
                output_dirs[scenario],
                workflow_components[workflow],
                scale,
            ).items():
                pieces = []

                for path in paths:
                    key = (path, location_id)

                    if key not in cache:
                        cache[key] = load_component_mm(path, location_id)

                    years, samples = cache[key]
                    mask = (
                        (years >= config.year_range[0])
                        & (years <= config.year_range[1])
                    )
                    years = years[mask]
                    samples = samples[:, mask]

                    if (
                        selected_years is not None
                        and not np.array_equal(years, selected_years)
                    ):
                        raise ValueError(f"Year mismatch in {workflow} {component}")

                    selected_years = years
                    pieces.append(samples)

                component_samples[component] = np.sum(pieces, axis=0)

            variances, fractions = variance_decomposition(component_samples)
            results[scenario][workflow] = {
                "years": selected_years,
                "variance": variances,
                "fraction": fractions,
            }

    return results


def variance_years(output_dirs, workflow_components, scenarios, workflows,
                   scale="global"):
    """Years present in every file a variance figure reads, sorted.

    load_variance_results cuts config.year_range while it reads, so a
    year menu has to come from the files first. A range picked from these
    years stays inside every file; a file holding extra years inside the
    range still raises load_variance_results' year mismatch.
    """
    shared = None

    for scenario in scenarios:
        for workflow in workflows:
            components = variance_component_paths(
                output_dirs[scenario], workflow_components[workflow], scale
            )

            for paths in components.values():
                for path in paths:
                    years = set(read_years(path).tolist())
                    shared = years if shared is None else shared & years

    return sorted(shared or ())
