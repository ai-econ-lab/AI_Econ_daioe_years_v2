"""Great Tables rendering with readable column headers."""

from typing import TYPE_CHECKING

from shiny import ui

from .brand import BODY_FONT
from .constants import METRICS
from .export import strip_icon

if TYPE_CHECKING:
    import pandas as pd

_COLUMN_NAMES: dict[str, str] = {
    "ssyk_code": "SSYK Code",
    "age_group": "Age Group",
    "count": "Employees",
    "sex": "Gender",
    "level": "SSYK Level",
    "daioe_carried_forward": "AI Scores Copied From Last DAIOE Year",
} | {
    f"{prefix}chg_{lag}y": f"Emp Change {lag}yr ({unit})"
    for prefix, unit in (("", "#"), ("pct_", "%"))
    for lag in (1, 3, 5)
}

# Text placed after the metric's name, by column prefix and suffix. The
# percentile entries come first because "_wavg" also matches them.
_METRIC_COLUMNS: list[tuple[str, str, str]] = [
    ("pctl_", "_wavg", "Percentile (Weighted Avg)"),
    ("pctl_", "_avg", "Percentile (Average)"),
    ("", "_wavg", "(Weighted Avg)"),
    ("", "_avg", "(Average)"),
    ("", "_Level_Exposure", "Exposure Level"),
]


def readable_column_name(column: str) -> str:
    """Turn a dataset column name into a table header."""
    if column in _COLUMN_NAMES:
        return _COLUMN_NAMES[column]
    for prefix, suffix, text in _METRIC_COLUMNS:
        metric = column.removeprefix(prefix).removesuffix(suffix)
        if column == f"{prefix}{metric}{suffix}" and metric in METRICS:
            return f"{strip_icon(METRICS[metric])} {text}"
    return column.replace("_", " ").title()


def as_great_table_html(df: pd.DataFrame) -> ui.TagChild:
    """Render a data frame as an HTML table with readable headers."""
    import pandas as pd
    from great_tables import GT

    if df.empty:
        return ui.p("No data available for the selected filters.")

    df = df.rename(columns=readable_column_name)
    decimals = [c for c in df.columns if pd.api.types.is_float_dtype(df[c])]
    table = (
        GT(df)
        .opt_row_striping()
        .tab_options(
            table_font_names=[name.strip(' "') for name in BODY_FONT.split(",")],
            table_width="100%",
        )
        .opt_stylize(style=2, color="blue")
        .fmt_number(columns=decimals, decimals=2)
    )
    return ui.HTML(table.as_raw_html())
