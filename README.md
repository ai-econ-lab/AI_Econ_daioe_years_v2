---
title: DAIOE Years Explorer
emoji: 🤖
colorFrom: indigo
colorTo: blue
sdk: docker
app_file: app.py
pinned: false
---

# DAIOE Years Explorer: Swedish Occupations

A dashboard that combines yearly employment in Sweden with AI exposure scores, for occupations at all four SSYK 2012 levels. You can look at one occupation, compare up to five, or download the data.

**[Open the app](https://ai-econ-lab-daioe-explorer-years.hf.space)**. Its About tab explains the definitions and the limits of the data.

## Data

| Source | Content |
| --- | --- |
| [Swedish Occupational Register, SCB](https://www.scb.se/en/finding-statistics/statistics-by-subject-area/labour-market/labour-force-supply/the-swedish-occupational-register-with-statistics/) | Yearly employment by occupation, sex and age group |
| [DAIOE](https://ai-econlab.com/daioe/) | AI exposure scores by occupation |

Download the [newest dataset](https://github.com/ai-econ-lab/AI_Econ_daioe_years_v2/releases/latest/download/daioe_scb_years_processed.parquet) (Parquet). To cite a fixed version, use a dated [release](https://github.com/ai-econ-lab/AI_Econ_daioe_years_v2/releases), such as `dataset-2026-12-25`. Releases do not change once published.

## Development

The project uses [uv](https://docs.astral.sh/uv/).

```bash
# Run the app
uv run shiny run app.py --reload

# Run the tests: the app, then the two pipeline stages
uv run pytest
uv run --directory pipeline/scb pytest
uv run --directory pipeline/daioe pytest

# Lint and format
uv tool run ruff check .
uv tool run ruff format .

# Rebuild the dataset, saved in pipeline/daioe/data/
uv run --directory pipeline/scb python main.py
uv run --directory pipeline/daioe python main.py
```

| Folder | Content |
| --- | --- |
| `app.py`, `src/`, `md_files/` | The Shiny app and its texts |
| `data/` | The dataset the app reads, updated automatically |
| `pipeline/scb/` | Downloads employment from the SCB API |
| `pipeline/daioe/` | Adds the AI exposure scores and employment changes |
| `pipeline/validate.py` | Checks a new dataset has to pass |
| `tests/` | Tests for the app and the dataset checks |

To change something, open a pull request to `main`. Merging it updates the live app. Every day, `pipeline.yml` rebuilds and checks the dataset, and publishes a new release if the data changed.

Developed by the [AI-Econ Lab](https://ai-econlab.com).
