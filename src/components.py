"""Interface pieces used by more than one tab, and the employment boxes."""

from collections.abc import Callable

import faicons as fa
import plotly.graph_objects as go
from shiny import render
from shiny import ui as core_ui
from shiny.express import expressify, ui
from shinywidgets import render_widget

from .export import export_fig

SCB_SOURCE_MD = (
    "Source: [Swedish Occupational Register, SCB]"
    "(https://www.scb.se/en/finding-statistics/statistics-by-subject-area/"
    "labour-market/labour-force-supply/"
    "the-swedish-occupational-register-with-statistics/)"
)
SERIES_NOTE_MD = (
    "Ages 16 to 64. Compare 2023 with earlier years with care: "
    "SCB began estimating missing occupations that year (see About)."
)


def hint(text: str) -> core_ui.Tag:
    """Return small muted help text for below a sidebar input."""
    return core_ui.p(text, class_="text-muted small mt-n1 mb-2")


def _change_box(title: str, change: float | None) -> core_ui.Tag:
    """Return a value box for a percentage change, colored by its direction."""
    falling = change is not None and change < 0
    value, theme = "N/A", "secondary"
    if change is not None:
        value = f"{'▼' if falling else '▲'} {change:.0f}%"
        theme = "danger" if falling else "success"
    return core_ui.value_box(
        title=title,
        value=value,
        showcase=fa.icon_svg("arrow-trend-down" if falling else "arrow-trend-up"),
        theme=theme,
    )


def employment_boxes(summary: dict, occupation: str) -> core_ui.Tag:
    """Return the employment and 1, 3 and 5-year change boxes for an occupation."""
    return core_ui.div(
        core_ui.h6(
            f"National Employment of {occupation} (All Genders, Ages 16-64)",
            class_="mt-3 mb-2 fw-semibold",
        ),
        core_ui.layout_columns(
            core_ui.value_box(
                title="Employment",
                showcase=fa.icon_svg("users"),
                value=f"{summary['employment']:,}",
                theme="primary",
            ),
            _change_box("1-yr change", summary["pct_1y"]),
            _change_box("3-yr change", summary["pct_3y"]),
            _change_box("5-yr change", summary["pct_5y"]),
            col_widths=[3, 3, 3, 3],
        ),
        core_ui.markdown(
            f"Employment as at **{summary['year']}**. {SERIES_NOTE_MD}\n\n"
            f"{SCB_SOURCE_MD}",
        ),
    )


@expressify(has_docstring=True)
def chart_card(
    chart_id: str,
    title: str,
    info: str,
    filename: Callable[[], str],
    figure: Callable[[], go.Figure],
) -> None:
    """
    Show a chart in a card with an info button and a PNG download.

    Parameters
    ----------
    chart_id : str
        Output id of the chart; the download gets the same id with ``dl_``.
    title, info
        Card title and the text behind its info button.
    filename : Callable[[], str]
        Returns the name of the PNG file.
    figure : Callable[[], go.Figure]
        Returns the figure; called again when the inputs it reads change.

    """

    def chart() -> go.Figure:
        """Draw the figure."""
        return figure()

    def png():
        """Export the figure as PNG."""
        yield export_fig(figure())

    # Shiny uses the function name as the output id.
    chart.__name__ = chart_id
    png.__name__ = f"dl_{chart_id}"

    with ui.card(full_screen=True, height="700px"):
        with ui.card_header(class_="d-flex align-items-center gap-2"):
            ui.span(title)
            with ui.popover(placement="bottom"):
                fa.icon_svg("circle-info", height="1.2em")
                ui.span(info)
            with ui.span(class_="ms-auto"):
                render.download(
                    filename=filename,
                    media_type="image/png",
                    label=ui.span(fa.icon_svg("download"), title="Download as PNG"),
                )(png)
        render_widget(chart)
