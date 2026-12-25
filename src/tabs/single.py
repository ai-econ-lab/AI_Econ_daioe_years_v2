"""Single Occupation tab: employment and AI exposure of one occupation."""

import pandas as pd
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..calcs import get_occ_core, get_occ_employment_by_age
from ..charts import build_change_chart, build_count_chart
from ..components import chart_card, employment_boxes, hint
from ..data import (
    AGES,
    DEFAULT_LEVEL,
    INTRO_MD,
    LEVEL_CHOICES,
    OCCUPATION_CHOICES,
    OCCUPATION_OPTIONS,
    YEAR_MAX,
    YEAR_MIN,
    YEARS,
    lf,
)
from ..exposure_charts import build_exposure_bar


@expressify(has_docstring=True)
def _sidebar(app_input: Inputs) -> None:
    """Show the tab's inputs."""
    ui.div(
        ui.img(
            src="/logos/lab.svg",
            alt="AI-Econ Lab logo",
            style="width:100%; max-width:180px;",
        ),
        style="text-align:center; margin-bottom:1rem;",
    )
    ui.markdown(INTRO_MD)
    ui.hr()
    ui.input_select(
        "occ_level",
        "SSYK Level",
        choices=LEVEL_CHOICES,
        selected=DEFAULT_LEVEL,
    )
    hint("Sets the occupational detail level and updates the occupation list.")

    @render.ui
    def occupation_picker() -> ui.Tag:
        """Rebuild the picker per level, so it keeps its hidden search words."""
        options = OCCUPATION_OPTIONS[app_input.occ_level()]
        return ui.input_selectize(
            "occupation",
            "Occupation",
            choices=[],
            options={
                "options": options,
                "valueField": "value",
                "labelField": "label",
                "searchField": ["label", "sok"],
                "items": [options[0]["value"]],
                "placeholder": "Search occupation (svenska eller engelska)...",
            },
        )

    hint("Updates value boxes, AI exposure chart, and both employment charts.")
    ui.input_select(
        "occ_year",
        "Year",
        choices=[str(year) for year in YEARS],
        selected=str(YEAR_MAX),
    )
    hint("Year for AI exposure scores and value boxes.")
    ui.hr()
    ui.p("Employment trend filters:", class_="fw-semibold mb-1 small")
    hint("Controls the year range and age groups shown in both employment charts.")
    ui.input_slider(
        "chart_year_range",
        "Year range",
        min=YEAR_MIN,
        max=YEAR_MAX,
        value=[YEAR_MIN, YEAR_MAX],
        step=1,
        sep="",
    )
    ui.input_selectize(
        "chart_age_groups",
        "Age groups",
        choices=AGES,
        selected=AGES[:2],
        multiple=True,
    )
    hint("Each selected age group is a separate line in the employment charts.")
    ui.input_selectize(
        "chart_sex",
        "Gender overlay",
        choices={"men": "Men", "women": "Women"},
        selected=[],
        multiple=True,
    )
    hint("Overlay individual gender breakdowns alongside the aggregate series.")


@expressify(has_docstring=True)
def single_tab(app_input: Inputs) -> None:
    """Show the Single Occupation tab."""

    selected: reactive.Value[tuple[str, str]] = reactive.value()

    @reactive.effect
    def update_selected() -> None:
        """Pass on the level and occupation once the picker has caught up."""
        level, occupation = app_input.occ_level(), app_input.occupation()
        if occupation in OCCUPATION_CHOICES[level]:
            selected.set((level, occupation))

    @reactive.calc
    def core() -> tuple[dict | None, pd.DataFrame]:
        """Get the employment summary and AI exposure for the selected year."""
        summary, exposure = get_occ_core(
            lf,
            *selected(),
            int(app_input.occ_year()),
        )
        return summary, exposure.to_pandas()

    @reactive.calc
    def by_age() -> pd.DataFrame:
        """Get yearly employment for the selected age groups."""
        return get_occ_employment_by_age(
            lf,
            *selected(),
            app_input.chart_year_range(),
            list(app_input.chart_age_groups()),
            tuple(app_input.chart_sex()),
        ).to_pandas()

    def png_name(suffix: str) -> str:
        """Name a PNG after the selected occupation."""
        return f"{selected()[1].replace(' ', '_')}_{suffix}.png"

    with ui.nav_panel("Single Occupation"), ui.layout_sidebar():
        with ui.sidebar(title="Single Occupation", width=280):
            _sidebar(app_input)

        @render.ui
        def occ_value_boxes() -> ui.Tag:
            """Show the employment boxes."""
            summary = core()[0]
            if summary is None:
                return ui.p(
                    "No data for the selected occupation and year.",
                    class_="text-muted p-3",
                )
            return employment_boxes(summary, selected()[1])

        with ui.layout_columns(col_widths=12):
            chart_card(
                "occ_age_chart",
                "Annual Employment Change by Age Group",
                "Year-over-year percentage change in employment by age group. "
                "Values above zero indicate growth; below zero indicate decline.",
                lambda: png_name("employment_by_age"),
                lambda: build_change_chart(
                    by_age(),
                    "series",
                    f"Annual Employment Change of {selected()[1]} in Sweden",
                ),
            )
            chart_card(
                "occ_count_chart",
                "Employment by Age Group",
                "Absolute headcount by age group over the selected year range. "
                "Hover to see the 1-year percentage change.",
                lambda: png_name("employment_count"),
                lambda: build_count_chart(by_age(), selected()[1]),
            )
            chart_card(
                "occ_ai_bar",
                "AI Exposure by Sub-Domain",
                "Each bar shows how this occupation ranks against all others for "
                "that AI sub-domain. Higher percentile = higher relative AI exposure.",
                lambda: png_name("ai_exposure"),
                lambda: build_exposure_bar(
                    core()[1],
                    selected()[1],
                    int(app_input.occ_year()),
                ),
            )
