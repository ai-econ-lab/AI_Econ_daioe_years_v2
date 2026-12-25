"""Compare Occupations tab: up to five occupations side by side."""

import pandas as pd
import polars as pl
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..calcs import get_compare_all
from ..charts import build_change_chart
from ..components import chart_card, hint
from ..data import (
    AGES,
    DEFAULT_LEVEL,
    LEVEL_CHOICES,
    OCCUPATION_CHOICES,
    YEAR_MAX,
    YEARS,
    lf,
)
from ..exposure_charts import build_exposure_radar
from ..tables import as_great_table_html

ALL_LEVELS = "All Levels"


def occupation_choices(level: str) -> dict[str, str]:
    """
    Return the occupations to choose from at a level.

    With all levels, values are ``LEVEL|occupation`` and labels show the level,
    because names repeat across levels.
    """
    if level != ALL_LEVELS:
        return OCCUPATION_CHOICES[level]
    return {
        f"{one_level}|{name}": f"{name} [{label}]"
        for one_level, label in LEVEL_CHOICES.items()
        for name in OCCUPATION_CHOICES[one_level]
    }


def parse_selection(selected: tuple[str, ...], level: str) -> list[tuple[str, str]]:
    """Turn selected values into (level, occupation) pairs."""
    if level != ALL_LEVELS:
        return [(level, name) for name in selected]
    return [tuple(value.split("|", 1)) for value in selected]


def name_with_level(df: pl.DataFrame, level: str) -> pd.DataFrame:
    """Drop the level column, adding it to the names when levels are mixed."""
    if level == ALL_LEVELS:
        named = pl.format("{} [{}]", "occupation", "level")
        df = df.with_columns(named.alias("occupation"))
    return df.drop("level").to_pandas()


@expressify(has_docstring=True)
def _sidebar() -> None:
    """Show the tab's inputs."""
    ui.input_select(
        "comp_level",
        "SSYK Level",
        choices={ALL_LEVELS: ALL_LEVELS} | LEVEL_CHOICES,
        selected=DEFAULT_LEVEL,
    )
    ui.input_selectize(
        "comp_occs",
        "Occupations",
        choices={},
        multiple=True,
        options={"maxItems": 5, "placeholder": "Search occupation..."},
    )
    hint("Select up to five occupations to compare.")
    ui.input_selectize(
        "comp_age",
        "Age Groups",
        choices=AGES,
        selected=AGES[:2],
        multiple=True,
    )
    ui.input_select(
        "comp_year",
        "Year",
        choices=[str(year) for year in YEARS],
        selected=str(YEAR_MAX),
    )
    hint("Year for the AI radar chart and summary table.")


@expressify(has_docstring=True)
def compare_tab(app_input: Inputs) -> None:
    """Show the Compare Occupations tab."""

    @reactive.effect
    def update_occupations() -> None:
        """Offer the chosen level's occupations and select the first two."""
        choices = occupation_choices(app_input.comp_level())
        ui.update_selectize("comp_occs", choices=choices, selected=list(choices)[:2])

    selected: reactive.Value[tuple[str, tuple[str, ...]]] = reactive.value()

    @reactive.effect
    def update_selected() -> None:
        """Pass on the level and occupations once the list has caught up."""
        level, chosen = app_input.comp_level(), app_input.comp_occs()
        if set(chosen) <= set(occupation_choices(level)):
            selected.set((level, chosen))

    @reactive.calc
    def comparison() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Get the trend, summary and AI exposure of the selected occupations."""
        level, chosen = selected()
        frames = get_compare_all(
            lf,
            parse_selection(chosen, level),
            list(app_input.comp_age()),
            int(app_input.comp_year()),
        )
        return tuple(name_with_level(frame, level) for frame in frames)

    with ui.nav_panel("Compare Occupations"), ui.layout_sidebar():
        with ui.sidebar(title="Compare Occupations", width=280):
            _sidebar()

        with ui.card(fill=True, fillable=True):
            ui.card_header("Occupations Summary")

            @render.ui
            def comp_summary_table() -> ui.Tag:
                """Show the employment summary."""
                if not selected()[1] or not app_input.comp_age():
                    return ui.p(
                        "Select occupations and age groups from the sidebar "
                        "to compare.",
                        class_="text-muted p-3",
                    )
                return ui.div(
                    as_great_table_html(comparison()[1]),
                    style="overflow: auto; width: 100%; height: 100%;",
                )

        chart_card(
            "comp_radar_chart",
            "AI Exposure Comparison (percentile rank)",
            "Each axis shows a percentile rank (0-100). Outer position = higher "
            "relative AI exposure than other occupations.",
            lambda: "ai_radar.png",
            lambda: build_exposure_radar(comparison()[2]),
        )
        chart_card(
            "comp_employment_chart",
            "Annual Employment Change",
            "1-year percentage change in employment for each selected occupation "
            "and the selected age groups.",
            lambda: "comparison_employment.png",
            lambda: build_change_chart(
                comparison()[0],
                "occupation",
                "Annual Employment Change by Occupation in Sweden",
            ),
        )
