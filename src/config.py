"""One object holding everything a figure is allowed to vary."""

from dataclasses import dataclass, field


# Multiplier from metres, which is what io.load_component returns.
UNIT_SCALES = {
    "m":  1.0,
    "cm": 100.0,
    "mm": 1000.0,
    "ft": 1.0 / 0.3048,
}


@dataclass
class PlotConfig:
    """Every knob a figure exposes. Defaults reproduce the GMD figures."""

    scenarios: tuple[str, ...] = ("ssp126", "ssp245", "ssp370", "ssp585")

    percentiles: tuple[int, ...] = (5, 17, 50, 83, 95)

    # Year the range strip reports. Must be a year present in the files;
    # FACTS writes decadal steps, so 2150 and 2300 work but 2155 does not.
    target_year: int = 2100

    year_range: tuple[int, int] = (2020, 2100)

    # "global" reads the global mean and labels the axis GMSL, "local"
    # reads one tide gauge and labels it RSL.
    scale: str = "global"

    # Converted when plotted, so the results dict stays in metres.
    units: str = "m"

    show_light_band_5_95: bool = True
    show_dark_band_17_83: bool = True

    show_grid: bool = False

    # Inches. None derives it from the row and scenario-column count.
    figsize: tuple[float, float] | None = None

    # Gap between whiskers inside the range strip.
    range_spacing: float = 1.0

    # Gap between the line panel and its range strip, as a fraction of
    # the average column width. 0 butts them together.
    range_gap: float = 0.15

    module_colors: dict[str, object] = field(default_factory=dict)

    ssp_colors: dict[str, object] = field(default_factory=dict)

    # Panel row -> the components sharing that row. Empty gives every
    # component its own row.
    panel_groups: dict[str, list[str]] = field(default_factory=dict)

    # Workflow -> the scenarios drawn on that row, for the workflow
    # figures. Rows left out draw all of `scenarios`, which is the
    # default. Lets one workflow show fewer lines than the rest, the way
    # the GMD Fig3 notebook skips the combinations its run did not cover.
    # Component figures do not use this; there the scenarios are the
    # columns, and `scenarios` already picks them for the whole figure.
    row_scenarios: dict[str, tuple[str, ...]] = field(default_factory=dict)

    # Panel -> the modules drawn in that row, on a component figure.
    # Rows left out draw every module the component table holds. The
    # data is loaded either way, so the validation table still reports
    # the modules the plot leaves out.
    row_modules: dict[str, tuple[str, ...]] = field(default_factory=dict)

    # Row -> (ymin, ymax) in the units above, the only way to pin an axis.
    # Keyed by panel name on a component figure, workflow name on a
    # workflow figure. Nothing is pinned by default, since a limit that
    # suits one experiment or tide gauge will clip another.
    y_range_overrides: dict[str, tuple[float, float]] = field(
        default_factory=dict
    )

    @property
    def ylabel(self):
        quantity = "GMSL" if self.scale == "global" else "RSL"

        return f"{quantity} ({self.units})"

    @property
    def unit_scale(self):
        """Multiplier taking metres to the configured units."""
        if self.units not in UNIT_SCALES:
            raise ValueError(
                f"units={self.units!r} is not one of {sorted(UNIT_SCALES)}"
            )

        return UNIT_SCALES[self.units]


@dataclass
class VariancePlotConfig:
    """Configuration shared by the global and local variance figures."""

    scenarios: tuple[str, ...] = ("ssp126", "ssp585")
    workflows: tuple[str, ...] = ("wf1f", "wf2f", "wf3f", "wf4")
    components: tuple[str, ...] = ()
    year_range: tuple[int, int] = (2020, 2100)
    figsize: tuple[float, float] | None = None
    show_grid: bool = False
    colors: dict[str, object] = field(default_factory=dict)
    y_range_overrides: dict[str, tuple[float, float]] = field(
        default_factory=dict
    )
    reference_workflows: tuple[str, ...] = ("wf2f", "wf4")
