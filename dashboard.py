"""GMD figures dashboard: Figures 2 to 7 and their validation tables,
from one FACTS experiment on this machine. Two pages share the sidebar's
data picks: Plots draws the ticked figures, Component table gives their
validation tables without drawing anything.

Run it from this folder, so .streamlit/config.toml applies:

    cd facts.gmd.dashboard
    streamlit run dashboard.py

That config keeps the app on localhost and switches Streamlit's usage
statistics off; the app refuses to start without both. Figures, PDFs and
Excel files are built in memory and reach disk only through the
browser's download.

Each figure view is the matching cell of Gmd_notebooks_Combined.ipynb
with widgets in place of edited values. Loading, plotting and validation
all come from src/, so for the same settings a figure here and in the
notebook are the same figure, except that here the x axis ticks at the
data's years and the range strip reports the last year on it.
"""

import io
import os

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.components import (
    COMPONENT_FILES_GLOBAL,
    COMPONENT_FILES_LOCAL,
    MODULE_COLORS_GLOBAL,
    MODULE_COLORS_LOCAL,
    PANEL_GROUPS_GLOBAL,
    PANEL_GROUPS_LOCAL,
    SSP_COLORS,
    VARIANCE_COMPONENT_COLORS,
    VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL,
    VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL,
    WORKFLOWS,
)
from src.config import UNIT_SCALES, PlotConfig, VariancePlotConfig
from src.excel import export_validation_excel
from src.io import discover_runs, resolve_location_by_scenario, station_slug
from src.plotting import (
    plot_by_component,
    plot_by_workflow,
    plot_variance_decomposition,
    shading_caption,
    shading_tag,
)
from src.processing import (
    load_results,
    load_variance_results,
    load_workflow_results,
    variance_years,
)
from src.script import figure_script, variance_layout, year_ticks
from src.validation import (
    LOCAL_VARIANCE_VALIDATION_COLUMNS,
    VARIANCE_VALIDATION_COLUMNS,
    local_variance_validation_rows,
    validation_export_rows,
    variance_validation_rows,
)


# One entry per figure cell of the notebook. "defaults" holds the values
# that cell sets; anything it leaves out keeps the PlotConfig or
# VariancePlotConfig default, as it does in the notebook.
FIGURES = {
    "Fig2": {
        "label": "Fig2 - GMSL by component",
        "kind": "component",
        "scale": "global",
        "title": "GMSL contribution by component",
        "pdf": "Fig2-GMSL_Contribution_{shading}.pdf",
        "excel": "Fig2_Validation.xlsx",
        "defaults": {
            "show_dark_band_17_83": True,
            "show_light_band_5_95": False,
            "range_spacing": 1.0,
            "range_gap": 0.15,
        },
    },
    "Fig3": {
        "label": "Fig3 - GMSL by workflow",
        "kind": "workflow",
        "scale": "global",
        "title": "GMSL contribution by workflow",
        "pdf": "Fig3-GMSL_Contribution_{shading}.pdf",
        "excel": "Fig3_Validation.xlsx",
        "defaults": {
            "show_dark_band_17_83": False,
            "show_light_band_5_95": False,
            "range_spacing": 0.5,
            "range_gap": 0.009,
        },
    },
    "Fig4": {
        "label": "Fig4 - GMSL variance",
        "kind": "variance",
        "scale": "global",
        "pdf": "Fig4_VarDecomp_global.pdf",
        "excel": "Fig4_Variance_Validation.xlsx",
        "defaults": {
            "figsize": (10, 10),
            "y_range_overrides": {
                "wf1f": (0, 1),
                "wf2f": (0, 1.1),
                "wf3f": (0, 1),
                "wf4": (0, 1.6),
            },
        },
    },
    "Fig5": {
        "label": "Fig5 - RSL by component",
        "kind": "component",
        "scale": "local",
        "title": "RSL contribution by component",
        "pdf": "Fig5-RSL_Contribution_{station}_{loc_id}_{shading}.pdf",
        "excel": "Fig5_Validation.xlsx",
        "defaults": {
            "show_dark_band_17_83": False,
            "show_light_band_5_95": False,
            "range_spacing": 1.0,
            "range_gap": 0.15,
        },
    },
    "Fig6": {
        "label": "Fig6 - RSL by workflow",
        "kind": "workflow",
        "scale": "local",
        "title": "RSL contribution by workflow",
        "pdf": "Fig6-RSL_Contribution_{station}_{loc_id}_{shading}.pdf",
        "excel": "Fig6_Validation.xlsx",
        "defaults": {
            "show_dark_band_17_83": True,
            "show_light_band_5_95": False,
            "range_spacing": 1.0,
            "range_gap": 0.15,
        },
    },
    "Fig7": {
        "label": "Fig7 - RSL variance",
        "kind": "variance",
        "scale": "local",
        "pdf": "Fig7_VarDecomp_local_{station}_{loc_id}.pdf",
        "excel": "Fig7_Variance_Validation.xlsx",
        "defaults": {
            "figsize": (10, 10),
            "y_range_overrides": {
                "wf1f": (0, 1),
                "wf2f": (0, 1.05),
                "wf3f": (0, 1),
            },
        },
    },
}

# The folder holding src/, written into the Python scripts the figures offer.
GMD_RE = os.path.dirname(os.path.abspath(__file__))

# The notebook's VALIDATION_YEARS, kept where the data has them.
VALIDATION_YEARS = (2050, 2100)

TABLE_VIEW = "Component table"

# Label columns a component-table row can be filtered on, where a table
# has them. Years are picked above the tables already.
ROW_FILTERS = ("station", "scenario", "panel", "workflow", "component", "module")

TITLE = "FACTS GMD figures dashboard"

# The people and citation from the Bokeh dashboard's footer and the
# combined notebook's credits cell.
CREDITS = (
    "**Credits:** Tarun Theegela, Praveen Kumar, Bob Kopp  \n"
    "FACTS (Framework for Assessing Changes To Sea-level): "
    "[Kopp et al. (2023), Geosci. Model Dev.]"
    "(https://doi.org/10.5194/gmd-16-7461-2023)"
)


def in_order(chosen, canonical):
    """chosen, reordered as canonical, so colors and rows never move."""
    return tuple(item for item in canonical if item in chosen)


def shared_years(loaded):
    """Years every series in every results dict has, sorted."""
    shared = None

    for results in loaded:
        for groups in results.values():
            for entry in groups.values():
                # A tuple is a workflow total, a dict is modules under a component.
                for years, _ in [entry] if isinstance(entry, tuple) else entry.values():
                    years = set(years.tolist())
                    shared = years if shared is None else shared & years

    return sorted(shared or ())


@st.cache_data(show_spinner="Reading FACTS files")
def contribution_data(kind, output_dirs, scale, scenarios, loc_id):
    """One station's results (loc_id -1 is the global mean), loaded the
    way the notebook's Fig2/Fig5 ("component") or Fig3/Fig6 ("workflow")
    cell loads them."""
    percentiles = PlotConfig().percentiles

    if kind == "component":
        files = COMPONENT_FILES_GLOBAL if scale == "global" else COMPONENT_FILES_LOCAL

        return load_results(output_dirs, files, scenarios, percentiles, scale, loc_id)

    return load_workflow_results(
        output_dirs, WORKFLOWS, scenarios, percentiles, scale, loc_id
    )


def contribution_rows(loaded, config, years):
    """Validation rows for every station, as the notebook's Excel export."""
    rows, columns = [], None

    for station, loc_id, results in loaded:
        location = None if station is None else (station, int(loc_id))
        station_rows, columns = validation_export_rows(
            results, config, years=years, location=location
        )
        rows.extend(station_rows)

    return rows, columns


def year_settings(years, key):
    """x range and validation years, both picked from the years in the
    data. They start at the notebook's values when the data has them."""
    defaults = PlotConfig()
    start = (
        defaults.year_range
        if set(defaults.year_range) <= set(years)
        else (years[0], years[-1])
    )
    # The menu is part of the key, so a new menu starts from the defaults
    # rather than keeping picks made from the old one.
    key = f"{key}-" + "-".join(map(str, years))
    columns = st.columns(2)
    year_range = columns[0].select_slider(
        "Years (x axis)",
        years,
        value=start,
        key=f"{key}-range",
        persist_state="session",
    )
    validation_years = columns[1].multiselect(
        "Validation years",
        years,
        default=[year for year in VALIDATION_YEARS if year in years],
        help="Empty lists every year in the x range.",
        key=f"{key}-validation",
        persist_state="session",
    )

    return year_range, validation_years or None


def size_setting(figsize, key):
    """Figure size in inches, or None for the notebook's automatic size.

    Unticked, the boxes start from the size the figure was last drawn at,
    so the automatic sizing is read off the drawn figure, not copied here.
    """
    automatic = st.checkbox(
        "Automatic size",
        figsize is None,
        key=f"{key}-automatic",
        persist_state="session",
    )

    if automatic:
        return None

    width, height = figsize or st.session_state.get(
        f"{key}-drawn", plt.rcParams["figure.figsize"]
    )
    width_column, height_column = st.columns(2)

    return (
        width_column.number_input(
            "Width (in)",
            min_value=1.0,
            value=float(width),
            step=0.5,
            key=f"{key}-width",
            persist_state="session",
        ),
        height_column.number_input(
            "Height (in)",
            min_value=1.0,
            value=float(height),
            step=0.5,
            key=f"{key}-height",
            persist_state="session",
        ),
    )


def row_subsets(prefix, choices, key):
    """Per-row picks as the notebook's row_modules / row_scenarios dict:
    only rows narrowed below everything appear in it."""
    picked = {}

    for row, options in choices.items():
        # Options in the key: a new scenario list starts from all of them.
        chosen = st.multiselect(
            f"{prefix} {row}",
            options,
            default=options,
            key=f"{key}-{prefix}-{row}-" + "-".join(options),
            persist_state="session",
        )

        if len(chosen) < len(options):
            picked[row] = tuple(chosen)

    return picked


def pin_settings(rows, pinned, key):
    """y_range_overrides. A row is pinned only while its box is ticked;
    limits are in the figure's units, as in the notebook."""
    overrides = {}

    for row in rows:
        low, high = pinned.get(row, (0.0, 1.0))
        tick, low_column, high_column = st.columns([1, 2, 2])

        if tick.checkbox(
            f"Pin {row}",
            row in pinned,
            key=f"{key}-pin-{row}",
            persist_state="session",
        ):
            overrides[row] = (
                low_column.number_input(
                    f"{row} y min",
                    value=float(low),
                    key=f"{key}-low-{row}",
                    persist_state="session",
                ),
                high_column.number_input(
                    f"{row} y max",
                    value=float(high),
                    key=f"{key}-high-{row}",
                    persist_state="session",
                ),
            )

    return overrides


def contribution_settings(fig, scenarios, years):
    """The settings the notebook's Fig2, Fig3, Fig5 or Fig6 cell exposes,
    as widgets. Returns (PlotConfig, validation years)."""
    spec = FIGURES[fig]
    local = spec["scale"] == "local"
    defaults = PlotConfig(**spec["defaults"])
    year_range, validation_years = year_settings(years, fig)

    dark_column, light_column, units_column, grid_column = st.columns(4)
    show_dark = dark_column.checkbox(
        "17-83 band",
        defaults.show_dark_band_17_83,
        key=f"{fig}-dark",
        persist_state="session",
    )
    show_light = light_column.checkbox(
        "5-95 band",
        defaults.show_light_band_5_95,
        key=f"{fig}-light",
        persist_state="session",
    )
    units = units_column.selectbox(
        "Units",
        list(UNIT_SCALES),
        index=list(UNIT_SCALES).index(defaults.units),
        key=f"{fig}-units",
        persist_state="session",
    )
    show_grid = grid_column.checkbox(
        "Grid", defaults.show_grid, key=f"{fig}-grid", persist_state="session"
    )

    with st.expander("More settings"):
        figsize = size_setting(defaults.figsize, fig)
        spacing_column, gap_column = st.columns(2)
        range_spacing = spacing_column.number_input(
            "Whisker spacing",
            min_value=0.0,
            value=defaults.range_spacing,
            step=0.1,
            key=f"{fig}-spacing",
            persist_state="session",
        )
        range_gap = gap_column.number_input(
            "Plot-to-strip gap",
            min_value=0.0,
            value=defaults.range_gap,
            step=0.005,
            format="%.3f",
            key=f"{fig}-gap",
            persist_state="session",
        )

        if spec["kind"] == "component":
            panels = PANEL_GROUPS_LOCAL if local else PANEL_GROUPS_GLOBAL
            files = COMPONENT_FILES_LOCAL if local else COMPONENT_FILES_GLOBAL
            rows = list(panels)
            extra = {
                "module_colors": MODULE_COLORS_LOCAL if local else MODULE_COLORS_GLOBAL,
                "panel_groups": panels,
                "row_modules": row_subsets("Modules in", {
                    panel: [module for member in members for module in files[member]]
                    for panel, members in panels.items()
                }, fig),
            }
        else:
            rows = WORKFLOWS
            extra = {
                "ssp_colors": SSP_COLORS,
                "row_scenarios": row_subsets(
                    "Scenarios in",
                    {workflow: list(scenarios) for workflow in WORKFLOWS},
                    fig,
                ),
            }

        y_range_overrides = pin_settings(rows, defaults.y_range_overrides, fig)

    config = PlotConfig(
        scenarios=scenarios,
        scale=spec["scale"],
        units=units,
        # The range strip reports the last year on the x axis.
        target_year=year_range[1],
        year_range=year_range,
        show_dark_band_17_83=show_dark,
        show_light_band_5_95=show_light,
        show_grid=show_grid,
        figsize=figsize,
        range_spacing=range_spacing,
        range_gap=range_gap,
        y_range_overrides=y_range_overrides,
        **extra,
    )

    return config, validation_years


def show_figure(figure, filename, script, key):
    """Draw a figure on the page with its PDF download and the Python script
    that draws it, then free it."""
    pdf = io.BytesIO()
    figure.savefig(pdf, format="pdf", bbox_inches="tight")
    st.pyplot(figure)

    with st.container(horizontal=True):
        st.download_button(
            "Download PDF",
            pdf.getvalue(),
            file_name=filename,
            mime="application/pdf",
            on_click="ignore",
            key=key,
        )
        st.download_button(
            "Download Python",
            script,
            file_name=os.path.splitext(filename)[0] + ".py",
            mime="text/x-python",
            on_click="ignore",
            key=f"{key}-python",
        )

    plt.close(figure)


def select_rows_and_columns(rows, columns, key):
    """A column picker and one row filter per label column, above a
    component table. Returns the rows and columns left to show and export."""
    table = pd.DataFrame(rows, columns=columns)
    shown = in_order(
        st.multiselect(
            "Columns",
            list(columns),
            default=list(columns),
            key=f"{key}-columns",
            persist_state="session",
        ),
        columns,
    )
    # A column holding one value has nothing to filter.
    filters = [
        column
        for column in ROW_FILTERS
        if column in table and table[column].nunique() > 1
    ]

    for column, place in zip(filters, st.columns(len(filters)) if filters else []):
        options = list(dict.fromkeys(table[column]))
        chosen = place.multiselect(
            column,
            options,
            default=options,
            # Options in the key: new data starts from everything.
            key=f"{key}-rows-{column}-" + "-".join(map(str, options)),
            persist_state="session",
        )
        table = table[table[column].isin(chosen)]

    return list(table[list(shown)].itertuples(index=False, name=None)), shown


def show_table(rows, columns, filename, key):
    """Validation rows as a table, with their Excel download."""
    if not rows:
        st.info("No validation rows for these settings.")
        return

    st.dataframe(pd.DataFrame(rows, columns=columns), hide_index=True)
    st.download_button(
        "Download Excel",
        export_validation_excel(rows, columns, io.BytesIO()).getvalue(),
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click="ignore",
        key=f"{key}-excel",
    )


def contribution_view(fig, output_dirs, scenarios, places):
    """Fig2 and Fig5 (by component), Fig3 and Fig6 (by workflow)."""
    spec = FIGURES[fig]
    loaded = []

    for station, loc_id in places:
        try:
            loaded.append((
                station,
                loc_id,
                contribution_data(
                    spec["kind"], output_dirs, spec["scale"], scenarios, loc_id
                ),
            ))
        except Exception as error:
            st.exception(error)

    years = shared_years(results for _, _, results in loaded)

    if not years:
        st.error("No year is shared by every file this figure reads.")
        return

    config, validation_years = contribution_settings(fig, scenarios, years)
    plot = plot_by_component if spec["kind"] == "component" else plot_by_workflow

    for station, loc_id, results in loaded:
        title = (
            spec["title"]
            if station is None
            else f"{spec['title']} - {station} (PSMSL {loc_id})"
        )

        try:
            figure = plot(results, config)
        except Exception as error:
            st.exception(error)
            continue

        year_ticks(figure, years, config.year_range)
        # Where the Width/Height boxes start when Automatic size is unticked.
        st.session_state[f"{fig}-drawn"] = tuple(figure.get_size_inches())
        figure.suptitle(title, y=1.0)
        figure.text(
            0.5, 0.965, shading_caption(config), ha="center", fontsize=8, color="0.2"
        )
        pdf = spec["pdf"].format(
            station=station, loc_id=loc_id, shading=shading_tag(config)
        )
        show_figure(
            figure,
            pdf,
            figure_script(
                spec["label"], spec["kind"], GMD_RE, output_dirs, loc_id,
                years, config, pdf, title,
            ),
            key=f"{fig}-{loc_id}",
        )

    rows, columns = contribution_rows(loaded, config, validation_years)
    show_table(rows, columns, spec["excel"], key=fig)


def variance_files(scale):
    return (
        VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL
        if scale == "global"
        else VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL
    )


@st.cache_data(show_spinner=False)
def variance_menu(output_dirs, scale, scenarios, workflows):
    """Years every file of a Fig4 or Fig7 selection shares."""
    return variance_years(
        output_dirs, variance_files(scale), scenarios, workflows, scale
    )


@st.cache_data(show_spinner="Reading FACTS files")
def variance_data(output_dirs, scale, scenarios, workflows, year_range,
                  location_ids):
    """Fig4 or Fig7 results, loaded the way the notebook cells load them."""
    config = VariancePlotConfig(
        scenarios=scenarios, workflows=workflows, year_range=year_range
    )

    return load_variance_results(
        output_dirs,
        variance_files(scale),
        config,
        scale=scale,
        location_ids=location_ids,
    )


def variance_place(output_dirs, scale, scenarios, workflows, year_range, loc_id):
    """(station name, {scenario: PSMSL ID}, results) for one station, or
    (None, -1, results) for the global mean. Each run resolves the station
    in its own location.lst, as the notebook's Fig7 cell does."""
    if scale == "global":
        return None, -1, variance_data(
            output_dirs, scale, scenarios, workflows, year_range, -1
        )

    name, location_ids = resolve_location_by_scenario(
        output_dirs, scenarios, loc_id
    )

    return name, location_ids, variance_data(
        output_dirs, scale, scenarios, workflows, year_range, location_ids
    )


def variance_rows(location_results, config, years, scale):
    """Validation rows and columns, as the notebook's variance Excel export."""
    if scale == "local":
        return (
            local_variance_validation_rows(location_results, config, years),
            LOCAL_VARIANCE_VALIDATION_COLUMNS,
        )

    return (
        [
            row
            for _, _, results in location_results
            for row in variance_validation_rows(results, config, years)
        ],
        VARIANCE_VALIDATION_COLUMNS,
    )


def variance_view(fig, output_dirs, scenarios, places):
    """Fig4 (global) and Fig7 (one figure per station)."""
    spec = FIGURES[fig]
    scale = spec["scale"]
    defaults = VariancePlotConfig(**spec["defaults"])
    files = variance_files(scale)
    all_components = tuple(next(iter(files.values())))

    workflow_column, component_column = st.columns(2)
    workflows = in_order(
        workflow_column.multiselect(
            "Workflows",
            list(files),
            default=list(defaults.workflows),
            key=f"{fig}-workflows",
            persist_state="session",
        ),
        files,
    )
    components = in_order(
        component_column.multiselect(
            "Components",
            all_components,
            default=list(defaults.components or all_components),
            key=f"{fig}-components",
            persist_state="session",
        ),
        all_components,
    )

    if not workflows or not components:
        st.info("Pick at least one workflow and one component.")
        return

    try:
        years = variance_menu(output_dirs, scale, scenarios, workflows)
    except Exception as error:
        st.exception(error)
        return

    if not years:
        st.error("No year is shared by every file this figure reads.")
        return

    year_range, validation_years = year_settings(years, fig)
    show_grid = st.checkbox(
        "Grid", defaults.show_grid, key=f"{fig}-grid", persist_state="session"
    )

    with st.expander("More settings"):
        figsize = size_setting(defaults.figsize, fig)
        y_range_overrides = pin_settings(workflows, defaults.y_range_overrides, fig)

    config = VariancePlotConfig(
        scenarios=scenarios,
        workflows=workflows,
        components=() if components == all_components else components,
        year_range=year_range,
        figsize=figsize,
        show_grid=show_grid,
        colors=VARIANCE_COMPONENT_COLORS,
        y_range_overrides=y_range_overrides,
    )
    location_results = []

    for _, loc_id in places:
        try:
            name, location_ids, results = variance_place(
                output_dirs, scale, scenarios, workflows, year_range, loc_id
            )
            figure = plot_variance_decomposition(results, config, location_name=name)
        except Exception as error:
            st.exception(error)
            continue

        variance_layout(figure, years, year_range)
        st.session_state[f"{fig}-drawn"] = tuple(figure.get_size_inches())
        pdf = spec["pdf"].format(
            station=station_slug(name) if name else "",
            loc_id=location_ids[scenarios[0]] if name else "",
        )
        show_figure(
            figure,
            pdf,
            figure_script(
                spec["label"], spec["kind"], GMD_RE, output_dirs, loc_id,
                years, config, pdf,
            ),
            key=f"{fig}-{loc_id}",
        )
        location_results.append((name, location_ids, results))

    rows, columns = variance_rows(location_results, config, validation_years, scale)
    show_table(rows, columns, spec["excel"], key=fig)


# A fragment reruns on its own, so changing one view's settings redraws
# that view only; sidebar changes still redraw every ticked view.
@st.fragment
def figure_view(fig, output_dirs, stations):
    """One figure cell: its settings, the figure (one per station for the
    local figures) with PDF downloads, then its validation table."""
    spec = FIGURES[fig]
    st.header(spec["label"], divider="gray")
    scenarios = in_order(
        st.multiselect(
            "Scenarios in this figure",
            list(output_dirs),
            default=list(output_dirs),
            # The sidebar's list in the key: a new list starts from all of it.
            key=f"{fig}-scenarios-" + "-".join(output_dirs),
            persist_state="session",
        ),
        output_dirs,
    )

    if not scenarios:
        st.info("Pick at least one scenario for this figure.")
        return

    places = stations if spec["scale"] == "local" else [(None, -1)]

    if not places:
        st.info("Pick stations in the sidebar. This figure draws one per station.")
        return

    view = variance_view if spec["kind"] == "variance" else contribution_view
    view(
        fig, {scenario: output_dirs[scenario] for scenario in scenarios},
        scenarios, places,
    )


@st.fragment
def table_view(figs, output_dirs, stations):
    """The validation table of each figure in figs at its notebook
    settings, without drawing anything. Uses the sidebar's scenarios and
    stations."""
    st.header(TABLE_VIEW, divider="gray")
    st.caption(
        "The validation table of each figure without drawing it: the "
        "sidebar's scenarios and stations, each figure's notebook settings."
    )
    units = st.selectbox(
        "Units", list(UNIT_SCALES), key="table-units", persist_state="session"
    )
    scenarios = tuple(output_dirs)
    workflows = VariancePlotConfig().workflows
    # problems[fig] is a message or an error, shown under that figure's
    # heading instead of its table.
    menus, loaded, problems = {}, {}, {}

    for fig in figs:
        spec = FIGURES[fig]
        places = stations if spec["scale"] == "local" else [(None, -1)]

        if not places:
            problems[fig] = (
                "Pick stations in the sidebar. This table has rows for each "
                "station."
            )
            continue

        try:
            if spec["kind"] == "variance":
                menus[fig] = variance_menu(
                    output_dirs, spec["scale"], scenarios, workflows
                )
                loaded[fig] = places
            else:
                loaded[fig] = [
                    (
                        station,
                        loc_id,
                        contribution_data(
                            spec["kind"], output_dirs, spec["scale"],
                            scenarios, loc_id,
                        ),
                    )
                    for station, loc_id in places
                ]
                menus[fig] = shared_years(results for _, _, results in loaded[fig])
        except Exception as error:
            problems[fig] = error

    options = sorted(set().union(*menus.values()))
    years = st.multiselect(
        "Years",
        options,
        default=[year for year in VALIDATION_YEARS if year in options],
        key="table-years-" + "-".join(map(str, options)),
        persist_state="session",
    )

    for fig in figs:
        spec = FIGURES[fig]
        problem = problems.get(fig)
        wanted = [year for year in years if year in menus.get(fig, ())]
        st.subheader(spec["label"])

        if isinstance(problem, Exception):
            st.exception(problem)
            continue

        if problem:
            st.info(problem)
            continue

        if not wanted:
            st.info("Pick years above that this figure's data has.")
            continue

        try:
            if spec["kind"] == "variance":
                config = VariancePlotConfig(
                    **spec["defaults"],
                    scenarios=scenarios,
                    year_range=(min(wanted), max(wanted)),
                )
                location_results = [
                    variance_place(
                        output_dirs, spec["scale"], scenarios, workflows,
                        config.year_range, loc_id,
                    )
                    for _, loc_id in loaded[fig]
                ]
                rows, columns = variance_rows(
                    location_results, config, wanted, spec["scale"]
                )
            else:
                config = PlotConfig(
                    **spec["defaults"],
                    scenarios=scenarios,
                    scale=spec["scale"],
                    units=units,
                )
                rows, columns = contribution_rows(loaded[fig], config, wanted)
        except Exception as error:
            st.exception(error)
            continue

        rows, columns = select_rows_and_columns(rows, columns, key=f"table-{fig}")
        show_table(rows, columns, spec["excel"], key=f"table-{fig}")


def require_local_only():
    """Stop unless the app listens on localhost with usage statistics off."""
    if (
        st.get_option("server.address") in ("localhost", "127.0.0.1")
        and not st.get_option("browser.gatherUsageStats")
    ):
        return

    st.error(
        "Not started: this dashboard only runs on localhost with Streamlit's "
        "usage statistics off. Launch it from the repository folder so "
        ".streamlit/config.toml applies: streamlit run dashboard.py"
    )
    st.stop()


def sidebar():
    """The notebook's Paths cells, shared by both pages. Returns
    (output_dirs, stations), stopping the page until a root with runs and
    a scenario is chosen."""
    st.sidebar.header("Data")
    root = st.sidebar.text_input(
        "Experiment root",
        help="The folder whose immediate children are the runs, each "
        "holding output/*.nc, e.g. .../facts/exp.alt.emis",
    )

    if not root:
        st.info("Enter an experiment root in the sidebar.")
        st.stop()

    try:
        runs, location_lists, stations = discover_runs(root)
    except OSError as error:
        st.sidebar.error(str(error))
        st.stop()

    if not runs:
        st.sidebar.error("No folder directly under this root holds output/*.nc.")
        st.stop()

    st.sidebar.dataframe(
        pd.DataFrame({
            "run": list(runs),
            "files": [
                sum(name.endswith(".nc") for name in os.listdir(path))
                for path in runs.values()
            ],
            "stations": [len(stations[run]) for run in runs],
        }),
        hide_index=True,
    )

    scenarios = st.sidebar.multiselect("Scenarios", list(runs))
    station_list = st.sidebar.selectbox(
        "Station list",
        list(location_lists),
        help="Which run's location.lst the stations come from.",
    )
    targets = st.sidebar.multiselect(
        "Stations",
        stations[station_list],
        format_func=lambda station: f"{station[0]} ({station[1]})",
        help="Fig5, Fig6 and Fig7 have one figure and one set of table rows "
        "per station.",
    )

    if not scenarios:
        st.info("Pick at least one scenario in the sidebar.")
        st.stop()

    output_dirs = {scenario: runs[scenario] for scenario in in_order(scenarios, runs)}

    return output_dirs, targets


def figure_checklist(heading, ticked, key):
    """Sidebar checklist of Fig2 to Fig7, remembered across page switches."""
    st.sidebar.subheader(heading)

    return [
        fig
        for fig in FIGURES
        if st.sidebar.checkbox(
            FIGURES[fig]["label"],
            fig in ticked,
            key=f"{key}-{fig}",
            persist_state="session",
        )
    ]


def plots_page(output_dirs, stations):
    """The ticked figures, stacked, each with its own settings."""
    figs = figure_checklist("Figures", ("Fig2",), "plots")

    if not figs:
        st.info("Tick at least one figure in the sidebar.")

    for fig in figs:
        figure_view(fig, output_dirs, stations)


def tables_page(output_dirs, stations):
    """The ticked figures' validation tables, nothing drawn."""
    figs = figure_checklist("Tables", tuple(FIGURES), "tables")

    if not figs:
        st.info("Tick at least one figure in the sidebar.")
        return

    table_view(figs, output_dirs, stations)


def main():
    st.set_page_config(page_title=TITLE, layout="wide")
    require_local_only()

    # Both pages need the sidebar's data picks, known only once the sidebar
    # has run; the navigation is made first so its bar shows even before.
    picks = {}
    page = st.navigation(
        [
            st.Page(
                lambda: plots_page(**picks),
                title="Plots",
                url_path="plots",
                default=True,
            ),
            st.Page(
                lambda: tables_page(**picks), title=TABLE_VIEW, url_path="tables"
            ),
        ],
        position="top",
    )
    st.title(TITLE)

    # The credits are written before the page, into a spot below it, so
    # they stay at the bottom even when the sidebar stops the page early.
    body = st.container()
    st.divider()
    st.markdown(CREDITS)

    with body:
        picks["output_dirs"], picks["stations"] = sidebar()
        page.run()


# Streamlit runs this file as __main__; tests import it for FIGURES.
if __name__ == "__main__":
    main()
