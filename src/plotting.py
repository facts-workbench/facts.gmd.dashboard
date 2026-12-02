"""Two figure types, each usable at either scale.

    plot_by_component   one row per component, one column block per
                        scenario  (GMD Fig2 globally, Fig5 locally)

    plot_by_workflow    one row per workflow, all scenarios overlaid
                        (GMD Fig3 globally, Fig6 locally)

Neither builds a title, a caption or a filename. Those belong to the
notebook.
"""

import re

import matplotlib.pyplot as plt
import numpy as np

from .config import PlotConfig, VariancePlotConfig
from .processing import to_units


# Headroom above the data, as a fraction of the panel's range.
Y_PAD = 0.1

# Matplotlib's own default of 0.8 is too faint next to the shaded bands.
AXES_LINEWIDTH = 1.5


def format_scenario(scenario):
    """"ssp126" -> "SSP1-2.6". Names with no ssp<digits> pass through."""
    match = re.search(r"ssp(\d)(\d)(\d)", scenario, re.IGNORECASE)

    if not match:
        return scenario

    family, tens, units = match.groups()

    return f"SSP{family}-{tens}.{units}"


def shading_caption(config):
    """"Shading: 17-83% + 5-95%", or "Shading: none"."""
    bands = _band_tags(config)

    if not bands:
        return "Shading: none"

    return "Shading: " + " + ".join(tag + "%" for tag in bands)


def shading_tag(config):
    """Same as a filename fragment: "17-83_5-95", "no-shading"."""
    bands = _band_tags(config)

    return "_".join(bands) if bands else "no-shading"


def _band_tags(config):
    return [
        tag
        for shown, tag in [
            (config.show_dark_band_17_83, "17-83"),
            (config.show_light_band_5_95, "5-95"),
        ]
        if shown
    ]


def _year_index(years, target_year):
    """Position of target_year, refusing a year that is not in the file.

    FACTS writes decadal steps. Nearest-match would put 2160's numbers
    under a strip labelled 2155, and searching past the end of the record
    returns an index that is not there.
    """
    matches = np.flatnonzero(years == target_year)

    if len(matches) != 1:
        raise ValueError(
            f"target_year={target_year} is not one of the years in the "
            f"data: {years.tolist()}"
        )

    return int(matches[0])


def _strip_xlim(count, spacing):
    """x limits for a range strip holding count whiskers.

    Whiskers sit at 0, spacing, 2*spacing and so on. The left padding
    shrinks with the spacing, so tightening the whiskers also pulls the
    group towards the panel instead of stranding it mid-strip.

    The strip never spans less than one slot per whisker; without that
    floor the limits are a scaled copy of the positions and range_spacing
    has no visible effect. Spacing 1 and above is the original geometry.
    """
    pad = 0.5 * min(spacing, 1.0)
    drawn_span = max(count - 1, 0) * spacing

    return -pad, max(drawn_span + 0.5, count - pad, pad)


def _row_scenarios(workflow, scenarios, config):
    """The scenarios one workflow row draws, in the figure's own order.

    Order comes from config.scenarios rather than the override, so a
    scenario keeps its color and its place in the range strip whichever
    row it appears on.
    """
    wanted = config.row_scenarios.get(workflow)

    if wanted is None:
        return scenarios

    unknown = [s for s in wanted if s not in scenarios]

    if unknown:
        raise ValueError(
            f"row_scenarios[{workflow!r}] names {unknown}, which are not in "
            f"config.scenarios {tuple(scenarios)}"
        )

    drawn = [scenario for scenario in scenarios if scenario in set(wanted)]

    if not drawn:
        raise ValueError(f"row_scenarios[{workflow!r}] is empty")

    return drawn


def _row_modules(panel, available, config):
    """The modules one panel draws, in the component table's own order.

    Order comes from the table rather than the override, so a module
    keeps its color and its place in the range strip however the
    selection is written. None means draw them all.
    """
    wanted = config.row_modules.get(panel)

    if wanted is None:
        return None

    unknown = [m for m in wanted if m not in available]

    if unknown:
        raise ValueError(
            f"row_modules[{panel!r}] names {unknown}, which are not in "
            f"panel {panel!r} {tuple(available)}"
        )

    drawn = [module for module in available if module in set(wanted)]

    if not drawn:
        raise ValueError(f"row_modules[{panel!r}] is empty")

    return drawn


def _color(colors, key, position):
    """Mapped color, or the next cycle color when the key has none.

    rff / rco have no IPCC swatch, and neither does a module outside the
    lookup tables. Falling back keeps a curve and its shading one color,
    which passing None does not.
    """
    color = colors.get(key)

    if color is not None:
        return color

    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]

    return cycle[position % len(cycle)]


def _drawn_levels(config):
    """Percentiles actually on the axes.

    A band that is switched off must not hold the axis open, or the panel
    reserves room for a curve nobody can see.
    """
    levels = [50]

    if config.show_dark_band_17_83:
        levels += [17, 83]

    if config.show_light_band_5_95:
        levels += [5, 95]

    return levels


def _extent(series, config):
    """Range spanned by everything drawn, across a set of curves.

    Floor is clamped at 0 and released only by something drawn going
    negative. The whisker spans 5-95 whatever the shading is, so both its
    ends count; leaving the lower end out clips the whisker off the
    bottom, which is how a module like VLM loses most of its range.
    """
    levels = _drawn_levels(config)
    low, high = 0.0, 0.0

    for years, pct in series:
        mask = (
            (years >= config.year_range[0])
            & (years <= config.year_range[1])
        )

        for level in levels:
            low = min(low, float(np.min(pct[level][mask])))
            high = max(high, float(np.max(pct[level][mask])))

        index = _year_index(years, config.target_year)
        low = min(low, float(pct[5][index]))
        high = max(high, float(pct[95][index]))

    return low, high


def _pad(low, high, config):
    """Headroom above the data. Above only, the floor sits on the data."""
    return Y_PAD * (high - low) if high > low else Y_PAD


def _auto_ylim(series, config):
    """y-axis range for every curve on one axes."""
    low, high = _extent(series, config)

    return (low if low < 0 else 0.0, high + _pad(low, high, config))


def _panel_curves(panel, members, scenario_results, modules=None):
    """Yield (label, module, years, pct) for one panel, in draw order.

    Where a panel merges components the first member carries the panel's
    name and the others keep their own, giving "SD - tlm" alongside
    "VLM - kopp14" as in the original Fig5.

    modules, when given, restricts which of them are drawn.
    """
    for position, component in enumerate(members):
        for module, (years, pct) in scenario_results[component].items():

            if modules is not None and module not in modules:
                continue

            if len(members) == 1:
                label = module
            elif position == 0:
                label = f"{panel} - {module}"
            else:
                label = f"{component} - {module}"

            yield label, module, years, pct


def _panel_title(panel, members):
    """"GrIS", or "SD & VLM" for a panel that merges components."""
    if len(members) == 1:
        return panel

    return " & ".join([panel] + list(members[1:]))


def _draw_bands(ax, years, mask, pct, color, config):
    """Light 5-95 band, darker 17-83 band. Median drawn by the caller."""
    if config.show_light_band_5_95:
        ax.fill_between(
            years[mask], pct[5][mask], pct[95][mask],
            color=color, alpha=0.12, linewidth=0, zorder=1,
        )

    if config.show_dark_band_17_83:
        ax.fill_between(
            years[mask], pct[17][mask], pct[83][mask],
            color=color, alpha=0.25, linewidth=0, zorder=2,
        )


def _draw_range(ax, x_offset, pct, idx, color):
    """One entry in the range strip: 5-95 whisker, 17-83 whisker, median."""
    ax.errorbar(
        [x_offset], [pct[50][idx]],
        yerr=[
            [pct[50][idx] - pct[5][idx]],
            [pct[95][idx] - pct[50][idx]],
        ],
        fmt="none", ecolor=color, elinewidth=1, capsize=0,
    )

    ax.errorbar(
        [x_offset], [pct[50][idx]],
        yerr=[
            [pct[50][idx] - pct[17][idx]],
            [pct[83][idx] - pct[50][idx]],
        ],
        fmt="o", color=color, elinewidth=2.5, markersize=4,
    )


def plot_by_component(results, config: PlotConfig):
    """Sea level by scenario, component and module.

    results[scenario][component][module] = (years, percentiles).
    config.panel_groups decides the rows; empty gives every component one.
    config.row_modules can give a panel its own subset of modules.
    """
    results = to_units(results, config.unit_scale)
    scenarios = list(config.scenarios)

    if not scenarios:
        raise ValueError("No scenarios were provided.")

    panels = config.panel_groups or {
        component: [component] for component in results[scenarios[0]]
    }

    n_rows, n_scen = len(panels), len(scenarios)
    year_range = config.year_range

    with plt.rc_context({"axes.linewidth": AXES_LINEWIDTH}):

        fig = plt.figure(
            figsize=config.figsize or (6.5 * n_scen, 3 * n_rows)
        )

        # Per scenario: 4 columns of line plot, a narrow range strip, a
        # spacer before the next scenario block.
        width_ratios = [1, 1, 1, 1, 0.5, 1.3] * n_scen

        grid = plt.GridSpec(
            n_rows, 6 * n_scen, width_ratios=width_ratios,
            wspace=config.range_gap, hspace=0.5, top=0.95, figure=fig,
        )

        for row, (panel, members) in enumerate(panels.items()):

            row_modules = _row_modules(
                panel,
                [
                    module
                    for component in members
                    for module in results[scenarios[0]][component]
                ],
                config,
            )

            # Ceiling and padding are shared across the row, so panels
            # side by side can be read against each other.
            row_low, row_high = _extent(
                [
                    (years, pct)
                    for scenario in scenarios
                    for label, module, years, pct in _panel_curves(
                        panel, members, results[scenario], row_modules
                    )
                ],
                config,
            )

            pad = _pad(row_low, row_high, config)
            override = config.y_range_overrides.get(panel)

            for col_block, scenario in enumerate(scenarios):

                base = col_block * 6
                ax_line = fig.add_subplot(grid[row, base:base + 4])
                ax_range = fig.add_subplot(grid[row, base + 4])

                # Floor is this panel's own, so a column only drops below
                # zero when its own data does.
                panel_low, _ = _extent(
                    [
                        (years, pct)
                        for label, module, years, pct in _panel_curves(
                            panel, members, results[scenario], row_modules
                        )
                    ],
                    config,
                )

                ylim = override if override else (
                    panel_low if panel_low < 0 else 0.0,
                    row_high + pad,
                )

                drawn = 0

                for label, module, years, pct in _panel_curves(
                    panel, members, results[scenario], row_modules
                ):
                    mask = (
                        (years >= year_range[0])
                        & (years <= year_range[1])
                    )

                    if not np.any(mask):
                        raise ValueError(
                            f"No data within year range {year_range} "
                            f"for {scenario}/{panel}/{module}"
                        )

                    color = _color(config.module_colors, module, drawn)

                    _draw_bands(ax_line, years, mask, pct, color, config)

                    ax_line.plot(
                        years[mask], pct[50][mask],
                        label=label, color=color, zorder=3,
                    )

                    idx = _year_index(years, config.target_year)
                    _draw_range(
                        ax_range, drawn * config.range_spacing,
                        pct, idx, color,
                    )

                    drawn += 1

                ax_line.set_ylabel(config.ylabel)
                ax_line.set_xlim(year_range)
                ax_line.set_ylim(ylim)

                if ylim[0] < 0:
                    ax_line.axhline(0, color="0.7", linewidth=0.6, zorder=0)

                ax_line.tick_params(labelsize=8, right=True)

                if config.show_grid:
                    ax_line.set_axisbelow(True)
                    ax_line.grid(color="0.85", linewidth=0.6)

                if row != n_rows - 1:
                    ax_line.set_xticklabels([])

                ax_line.text(
                    0.98, 0.90,
                    f"{format_scenario(scenario)} : "
                    f"{_panel_title(panel, members)}",
                    transform=ax_line.transAxes,
                    ha="right", va="top", weight="bold", fontsize=9,
                )

                if col_block == 0:
                    ax_line.legend(loc="upper left", fontsize=7)

                ax_range.set_ylim(ylim)
                ax_range.set_xlim(*_strip_xlim(drawn, config.range_spacing))
                ax_range.axis("off")

    return fig


def plot_by_workflow(results, config: PlotConfig):
    """Total sea level per workflow, with the scenarios overlaid.

    results[scenario][workflow] = (years, percentiles).
    config.row_scenarios can give a workflow its own subset of scenarios.
    """
    results = to_units(results, config.unit_scale)
    scenarios = list(config.scenarios)

    if not scenarios:
        raise ValueError("No scenarios were provided.")

    workflows = list(results[scenarios[0]].keys())
    n_rows = len(workflows)
    year_range = config.year_range

    with plt.rc_context({"axes.linewidth": AXES_LINEWIDTH}):

        fig = plt.figure(figsize=config.figsize or (11, 3 * n_rows))

        # Same column shape as the component figure. Five equal columns
        # would push the range strip far off to the right.
        grid = plt.GridSpec(
            n_rows, 5, width_ratios=[1, 1, 1, 1, 0.5],
            wspace=config.range_gap, hspace=0.5, top=0.95, figure=fig,
        )

        for row, workflow in enumerate(workflows):

            row_scenarios = _row_scenarios(workflow, scenarios, config)

            ax_line = fig.add_subplot(grid[row, :4])
            ax_range = fig.add_subplot(grid[row, 4])

            # Range strip runs highest-emission first; the line plot and
            # its legend keep the SSP1-2.6 -> SSP5-8.5 order.
            range_x = {
                scenario: i * config.range_spacing
                for i, scenario in enumerate(reversed(row_scenarios))
            }

            ylim = config.y_range_overrides.get(
                workflow,
                _auto_ylim(
                    [results[scenario][workflow] for scenario in row_scenarios],
                    config,
                ),
            )

            for scenario in row_scenarios:

                years, pct = results[scenario][workflow]

                mask = (
                    (years >= year_range[0])
                    & (years <= year_range[1])
                )

                if not np.any(mask):
                    raise ValueError(
                        f"No data within year range {year_range} "
                        f"for {scenario}/{workflow}"
                    )

                color = _color(
                    config.ssp_colors, scenario, scenarios.index(scenario)
                )

                _draw_bands(ax_line, years, mask, pct, color, config)

                ax_line.plot(
                    years[mask], pct[50][mask],
                    label=format_scenario(scenario), color=color, zorder=3,
                )

                idx = _year_index(years, config.target_year)
                _draw_range(ax_range, range_x[scenario], pct, idx, color)

            ax_line.set_ylabel(config.ylabel)
            ax_line.set_xlim(year_range)
            ax_line.set_ylim(ylim)

            if ylim[0] < 0:
                ax_line.axhline(0, color="0.7", linewidth=0.6, zorder=0)

            ax_line.tick_params(labelsize=8, right=True)

            if config.show_grid:
                ax_line.set_axisbelow(True)
                ax_line.grid(color="0.85", linewidth=0.6)

            if row != n_rows - 1:
                ax_line.set_xticklabels([])

            ax_line.text(
                0.98, 0.9, f"Workflow {workflow[2:]}",
                transform=ax_line.transAxes,
                ha="right", va="top", weight="bold", fontsize=9,
            )

            if row == 0:
                ax_line.legend(loc="upper left", fontsize=7)

            ax_range.set_ylim(ylim)
            ax_range.set_xlim(
                *_strip_xlim(len(row_scenarios), config.range_spacing)
            )
            ax_range.axis("off")

    return fig


def plot_variance_decomposition(results, config: VariancePlotConfig,
                                location_name=None):
    """Component variance fractions by workflow and scenario."""
    if not config.scenarios or not config.workflows:
        raise ValueError("Select at least one scenario and workflow")

    n_rows = len(config.workflows)
    n_columns = len(config.scenarios)
    figure, axes = plt.subplots(
        n_rows,
        n_columns,
        squeeze=False,
        figsize=config.figsize or (5 * n_columns, 2.5 * n_rows),
    )
    is_local = location_name is not None
    legend_workflow = (
        "wf2f" if "wf2f" in config.workflows else config.workflows[0]
    )

    for row, workflow in enumerate(config.workflows):
        for column, scenario in enumerate(config.scenarios):
            axis = axes[row, column]
            entry = results[scenario][workflow]
            available = tuple(entry["fraction"])
            components = config.components or available
            missing = [
                component
                for component in components
                if component not in available
            ]

            if missing:
                raise KeyError(
                    f"{workflow} has no components {missing}; "
                    f"available: {list(available)}"
                )

            axis.stackplot(
                entry["years"],
                *(entry["fraction"][name] for name in components),
                labels=components,
                colors=[config.colors[name] for name in components],
            )

            if workflow in config.y_range_overrides:
                axis.set_ylim(config.y_range_overrides[workflow])
            else:
                axis.set_ylim(0, axis.get_ylim()[1] + 0.02)

            if workflow in config.reference_workflows:
                axis.axhline(1, color="black")

            if row == 0:
                scenario_title = format_scenario(scenario)
                axis.set_title(
                    f"{location_name}: {scenario_title}"
                    if is_local
                    else scenario_title
                )

            if row != n_rows - 1:
                axis.tick_params(labelbottom=False)

            axis.set_xlim(config.year_range)
            axis.set_ylabel("Fraction of variance")
            axis.text(
                0.7 if is_local else 0.07,
                0.1,
                f"Workflow {workflow[2:]}",
                transform=axis.transAxes,
                ha="left",
                va="top",
                weight="bold",
                fontsize=10,
            )
            axis.tick_params(axis="both", labelsize=10, right=True)
            axis.set_axisbelow(True)

            if config.show_grid:
                axis.grid(color="0.85", linewidth=0.6)

            if (
                (is_local and row == 0 and column == n_columns - 1)
                or (
                    not is_local
                    and workflow == legend_workflow
                    and column == 0
                )
            ):
                axis.legend(loc="lower left" if is_local else "lower right")

    figure.subplots_adjust(wspace=0.35, hspace=0.4)

    return figure
