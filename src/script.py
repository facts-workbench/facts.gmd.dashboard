"""What the dashboard and the Python scripts it exports share: the x axis ticks the dashboard puts on a figure, and the
script text that draws the same figure from the same settings."""

from dataclasses import fields
from pathlib import Path

import numpy as np

from src import components

# The shared colour tables, by identity: a config holding one is written with its name, not its contents.
CONSTANTS = {
    id(value): name
    for name, value in vars(components).items()
    if name.isupper() and isinstance(value, dict)
}

HEAD = '''"""{label}, as drawn in the dashboard with the settings picked there.
Run it in the environment that runs the GMD notebook: python <this file>. It writes
{pdf} and {png} in the folder it is run from.
Change the settings and run it again; `fig` is a matplotlib figure, so it can be changed before it is saved."""

import sys

GMD_RE = {gmd_re!r}  # the folder holding src/
sys.path.insert(0, GMD_RE)

{imports}
OUTPUT_DIRS = {output_dirs}
LOC_ID = {loc_id}  # PSMSL station ID; -1 is the global mean
YEARS = {years}  # the years in the data: the x axis ticks at those inside year_range
{title}
config = {config}

'''

# The loading and drawing calls of each figure kind, after the settings. {S} is GLOBAL or LOCAL.
CALLS = {
    "component": """\
results = load_results(
    output_dirs=OUTPUT_DIRS,
    component_files=COMPONENT_FILES_{S},
    scenarios=config.scenarios,
    percentiles=config.percentiles,
    scale=config.scale,
    loc_id=LOC_ID,
)
fig = plot_by_component(results, config)
""",
    "workflow": """\
results = load_workflow_results(
    output_dirs=OUTPUT_DIRS,
    workflows=WORKFLOWS,
    scenarios=config.scenarios,
    percentiles=config.percentiles,
    scale=config.scale,
    loc_id=LOC_ID,
)
fig = plot_by_workflow(results, config)
""",
    "variance-global": """\
results = load_variance_results(
    OUTPUT_DIRS,
    VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL,
    config,
    scale="global",
    location_ids=LOC_ID,
)
fig = plot_variance_decomposition(results, config)
""",
    "variance-local": """\
station, location_ids = resolve_location_by_scenario(OUTPUT_DIRS, config.scenarios, LOC_ID)
results = load_variance_results(
    OUTPUT_DIRS,
    VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL,
    config,
    scale="local",
    location_ids=location_ids,
)
fig = plot_variance_decomposition(results, config, location_name=station)
""",
}
# After the call: the figure kinds that get the dashboard's title and shading note.
TITLED = """\
fig.suptitle(TITLE, y=1.0)
fig.text(0.5, 0.965, shading_caption(config), ha="center", fontsize=8, color="0.2")
"""
SAVE = """\
fig.savefig({pdf!r}, format="pdf", bbox_inches="tight")
fig.savefig({png!r}, bbox_inches="tight")
"""
# The table each call reads, from src.components.
NEEDS = {
    "component": "COMPONENT_FILES_{S}",
    "workflow": "WORKFLOWS",
    "variance-global": "VARIANCE_WORKFLOW_COMPONENT_FILES_GLOBAL",
    "variance-local": "VARIANCE_WORKFLOW_COMPONENT_FILES_LOCAL",
}
# What each call needs imported besides the config class and the colour tables.
IMPORTS = {
    "component": [("src.plotting", ["plot_by_component", "shading_caption"]),
                  ("src.processing", ["load_results"])],
    "workflow": [("src.plotting", ["plot_by_workflow", "shading_caption"]),
                 ("src.processing", ["load_workflow_results"])],
    "variance-global": [("src.plotting", ["plot_variance_decomposition"]),
                        ("src.processing", ["load_variance_results"])],
    "variance-local": [("src.io", ["resolve_location_by_scenario"]),
                       ("src.plotting", ["plot_variance_decomposition"]),
                       ("src.processing", ["load_variance_results"])],
}


def year_ticks(figure, years, year_range):
    """Tick the x axis at the data's own years inside the range, so
    2020-2050 reads 2020, 2030, 2040, 2050 rather than every 5 years."""
    ticks = [year for year in years if year_range[0] <= year <= year_range[1]]

    for axis in figure.axes:
        # src sets every year axis to the x range; range strips have their own.
        if axis.get_xlim() == year_range:
            axis.set_xticks(ticks)


def variance_layout(figure, years, year_range):
    """Tidy a variance figure after src draws it: thin the year ticks to
    what a panel can hold, leave room for the y labels, and move the
    workflow labels and the legend outside the panels so they cover no data."""
    axes = [axis for axis in figure.axes if axis.get_xlim() == year_range]
    columns = {axis.get_subplotspec().colspan.start for axis in axes}
    panel_width = figure.get_figwidth() * 0.775 / len(columns)

    # A y label and its tick labels need about 0.9 in between panels.
    figure.subplots_adjust(wspace=max(0.35, 0.9 / panel_width))
    panel_width = axes[0].get_position().width * figure.get_figwidth()

    # Every data year, always: flat if they fit at 0.45 in a label, else
    # turned to 90 degrees. A narrow figure gets wider via Width, not fewer years.
    ticks = [year for year in years if year_range[0] <= year <= year_range[1]]
    if panel_width < 0.45 * len(ticks):
        for axis in axes:
            axis.tick_params(axis="x", labelrotation=90)
    year_ticks(figure, ticks, year_range)

    handles = []
    for axis in axes:
        if axis.get_legend() is not None:
            handles, labels = axis.get_legend_handles_labels()
            axis.get_legend().remove()

        for text in axis.texts:
            if text.get_text().startswith("Workflow"):
                label = text.get_text()
                text.remove()
                if axis.get_subplotspec().colspan.start == max(columns):
                    axis.text(
                        1.02, 0.5, label, transform=axis.transAxes,
                        rotation=270, ha="left", va="center",
                        weight="bold", fontsize=10,
                    )

    if handles:
        last = max(axes, key=lambda axis: axis.get_position().x1)
        figure.legend(
            handles, labels, loc="center left",
            bbox_to_anchor=(last.get_position().x1 + 0.04, 0.5),
        )


def _source(value, indent="", used=None):
    """Python source of a setting: a shared colour table by name (noted in `used`), numpy numbers as plain ones, lists as
    tuples, and a dict that does not fit a line one entry per line."""
    if id(value) in CONSTANTS:
        used.add(CONSTANTS[id(value)])
        return CONSTANTS[id(value)]
    if isinstance(value, np.generic):
        return repr(value.item())
    if isinstance(value, (list, tuple)):
        items = [_source(item, indent, used) for item in value]
        return f"({', '.join(items)}{',' if len(items) == 1 else ''})"
    if isinstance(value, dict):
        items = [f"{key!r}: {_source(item, indent + '    ', used)}" for key, item in value.items()]
        if sum(map(len, items)) <= 60:
            return "{" + ", ".join(items) + "}"
        return "{\n" + "".join(f"{indent}    {item},\n" for item in items) + indent + "}"
    return repr(value)


def figure_script(label, kind, gmd_re, output_dirs, loc_id, years, config, pdf, title=None):
    """The script that draws one dashboard figure. `kind` is "component" or "workflow" (Fig2, 3, 5, 6, drawn under `title`)
    or "variance" (Fig4, 7); `config` is the PlotConfig or VariancePlotConfig the dashboard drew with, `output_dirs` the
    runs it read, `loc_id` the station (-1 for the global mean), `years` the data's years, `pdf` the file name the
    figure is saved under, `gmd_re` the folder holding src/."""
    scale = "LOCAL" if loc_id != -1 else "GLOBAL"
    calls = f"variance-{scale.lower()}" if kind == "variance" else kind
    used = set()
    settings = "".join(
        f"    {field.name}={_source(getattr(config, field.name), '    ', used)},\n"
        for field in fields(config)
        if field.name != "percentiles"
    )
    names = used | {NEEDS[calls].format(S=scale)}
    config_class = type(config).__name__
    finish = "variance_layout" if kind == "variance" else "year_ticks"
    imports = [("src.components", sorted(names)), ("src.config", [config_class]), ("src.script", [finish]),
               *IMPORTS[calls]]
    png = str(Path(pdf).with_suffix(".png"))
    return (
        HEAD.format(
            label=label, pdf=pdf, png=png, gmd_re=gmd_re,
            imports="".join(f"from {module} import {', '.join(sorted(items))}\n" for module, items in sorted(imports)),
            output_dirs=_source(dict(output_dirs), "", used), loc_id=loc_id, years=_source(list(years)),
            title=f"TITLE = {title!r}\n" if title else "", config=f"{config_class}(\n{settings})",
        )
        + CALLS[calls].format(S=scale)
        + f"{finish}(fig, YEARS, config.year_range)\n"
        + (TITLED if title else "")
        + SAVE.format(pdf=pdf, png=png)
    )
