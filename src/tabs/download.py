"""Download Data tab: filter the full dataset and export it."""

from collections.abc import Iterator
from datetime import datetime

import polars as pl
from shiny import Inputs, reactive, render
from shiny.express import expressify, ui

from ..constants import FIRST_COLS
from ..data import (
    DEFAULT_LEVEL,
    DOWNLOAD_AGES,
    LEVEL_CHOICES,
    OCCUPATION_CHOICES,
    SEXES,
    YEAR_MAX,
    YEAR_MIN,
    full_lf,
)
from ..export import FORMATS, export_data
from ..tables import as_great_table_html


@expressify(has_docstring=True)
def _filters() -> None:
    """Show the download filters."""
    ui.input_select(
        "download_level",
        "SSYK Level",
        choices=LEVEL_CHOICES,
        selected=DEFAULT_LEVEL,
    )
    ui.input_slider(
        "download_years",
        "Year range",
        min=YEAR_MIN,
        max=YEAR_MAX,
        value=[YEAR_MIN, YEAR_MAX],
        step=1,
        sep="",
    )
    ui.input_checkbox_group(
        "download_sex",
        "Gender",
        choices={"men": "Men", "women": "Women"},
        selected=SEXES,
        inline=True,
    )
    ui.input_select(
        "download_age",
        "Age Group",
        choices={"All": "All ages"} | {age: age for age in DOWNLOAD_AGES},
        selected="All",
    )
    ui.input_selectize(
        "download_occupation",
        "Occupations",
        choices=OCCUPATION_CHOICES[DEFAULT_LEVEL],
        multiple=True,
        options={"placeholder": "Leave empty to include all..."},
    )
    ui.input_select(
        "download_format",
        "Format",
        choices={"csv": "CSV", "parquet": "Parquet", "excel": "Excel"},
        selected="csv",
    )
    ui.hr()


@expressify(has_docstring=True)
def download_tab(app_input: Inputs) -> None:
    """Show the Download Data tab."""

    @reactive.effect
    def update_occupations() -> None:
        """Offer the chosen level's occupations."""
        ui.update_selectize(
            "download_occupation",
            choices=OCCUPATION_CHOICES[app_input.download_level()],
            selected=[],
        )

    @reactive.calc
    def selection() -> pl.DataFrame:
        """Apply the filters; an empty filter means no restriction."""
        rows = full_lf.filter(
            pl.col("level") == app_input.download_level(),
            pl.col("year").is_between(*app_input.download_years()),
        )
        if sexes := app_input.download_sex():
            rows = rows.filter(pl.col("sex").is_in(sexes))
        if (age := app_input.download_age()) != "All":
            rows = rows.filter(pl.col("age_group") == age)
        if occupations := app_input.download_occupation():
            rows = rows.filter(pl.col("occupation").is_in(occupations))
        return rows.collect()

    with ui.nav_panel("Download Data"), ui.layout_sidebar():
        with ui.sidebar(title="Download Filters", width=280):
            _filters()

            @render.download(
                filename=lambda: (
                    f"daioe_swedish_occupations_{datetime.now():%Y-%m-%d}"
                    f".{FORMATS[app_input.download_format()][0]}"
                ),
                media_type=lambda: FORMATS[app_input.download_format()][1],
                label="Download",
            )
            def download_data() -> Iterator[str | bytes]:
                """Export the filtered rows in the chosen format."""
                yield export_data(
                    selection().to_pandas(),
                    app_input.download_format(),
                )

        ui.p(
            "Export row-level yearly occupation data including employment counts, "
            "percentage changes, and AI exposure scores. Use the sidebar to filter "
            "by level, year range, gender, age group, and occupation. Unlike the "
            "charts, the data include ages 65 to 69, which SCB reports from 2023; "
            "zeros for that band in earlier years mean not reported.",
            class_="text-muted mb-3",
        )

        with ui.layout_columns(col_widths=[6, 6]):
            with ui.value_box(theme="primary"):
                "Rows"

                @render.text
                def dl_row_count() -> str:
                    """Show the number of rows."""
                    return f"{selection().height:,}"

            with ui.value_box(theme="primary"):
                "Columns"

                @render.text
                def dl_col_count() -> str:
                    """Show the number of columns."""
                    return f"{selection().width:,}"

        with ui.card(full_screen=True):
            ui.card_header("Data Preview (first 50 rows)")

            @render.ui
            def dl_preview() -> ui.Tag:
                """Show the first rows, with the main columns first."""
                rows = selection().head(50)
                return as_great_table_html(
                    rows.select(*FIRST_COLS, pl.exclude(FIRST_COLS)).to_pandas(),
                )
