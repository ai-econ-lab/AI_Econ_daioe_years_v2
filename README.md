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

An interactive dashboard that brings together yearly employment statistics from Statistics Sweden (SCB) and AI-exposure scores from the DAIOE framework. Built to support research into how AI may be reshaping labor market outcomes across Swedish occupations at all four SSYK 2012 levels.

## Features

**Single Occupation**
Inspect one occupation at a time. View employment value boxes (1/3/5-year change, all sexes), an AI exposure bar chart ranked by percentile across sub-domains, and two employment trend charts (percentage change and absolute headcount) broken down by age group. An optional sex overlay appends per-sex lines alongside the aggregate series.

**Compare Occupations**
Select up to five occupations side by side, with support for cross-level comparison via "All Levels" mode. Includes a summary table with employment and percentage changes, a radar chart comparing AI percentile scores across sub-domains, and a combined annual employment change line chart.

**Download Data**
Filter by SSYK level, year range, sex, age group, and occupation, then export the underlying row-level data as CSV, Parquet, or Excel. The download includes ages 65 to 69, which SCB reports only from 2023; the charts and tables cover ages 16 to 64.

**About**
Data sources, key concept definitions, SSYK level descriptions, DAIOE sub-domain coverage, and caveats.

## Data Sources

| Source | Description |
| --- | --- |
| [Swedish Occupational Register, SCB](https://www.scb.se/en/finding-statistics/statistics-by-subject-area/labour-market/labour-force-supply/the-swedish-occupational-register-with-statistics/) | Yearly employment counts and changes by occupation, sex, and age group |
| [DAIOE Framework](https://www.ai-econlab.com/ai-exposure-daioe) | Data-driven AI Occupational Exposure scores across multiple AI capability sub-domains |

**Coverage:** Sweden, SSYK 2012 levels 1–4 (major groups through unit groups), updated yearly.

## Dataset Releases

The dataset the app reads, `daioe_scb_years_processed.parquet`, is also published as a GitHub release asset. `dataset-latest` holds the current file and is overwritten on every run. Each time the content changes, a dated release, `dataset-YYYY-MM-DD`, is also created; later runs leave it as it is (unless the data changes again on the same day), so cite one of those for a fixed version. GitHub shows each file's SHA-256 next to the asset. List them with:

```bash
gh release list --repo ai-econ-lab/AI_Econ_daioe_years_v2
```

## Tech Stack

- **[Shiny for Python](https://shiny.posit.co/py/)** (Express syntax) for the interactive UI
- **[Polars](https://pola.rs/)** for all data wrangling via lazy evaluation
- **[Plotly](https://plotly.com/python/)** for interactive charts
- **[Great Tables](https://posit-dev.github.io/great-tables/)** for styled summary tables
- **[uv](https://github.com/astral-sh/uv)** for dependency management
- **Docker** for containerized deployment on Hugging Face Spaces

## Local Development

```bash
# Install dependencies
uv sync

# Run the app with auto-reload
uv run shiny run app.py --reload

# Lint and format
uv tool run ruff check .
uv tool run ruff format .

# Run the tests: the app, then the two pipeline stages
uv run pytest
uv run --directory pipeline/scb pytest
uv run --directory pipeline/daioe pytest

# Rebuild the dataset; the result is pipeline/daioe/data/daioe_scb_years_processed.parquet
uv run --directory pipeline/scb python main.py
uv run --directory pipeline/daioe python main.py

# Build and run the Docker image
docker build -t ai-econ-daioe-years .
docker run --rm -p 7860:7860 ai-econ-daioe-years
```

## Project Structure

```
app.py                                    # Shiny Express app: theme and the four tabs
src/
  tabs/                                   # One module per tab
  components.py                           # Chart card and employment boxes
  data.py                                 # Dataset, input choices, markdown loading
  brand.py                                # Fonts and colors from _brand.yml
  constants.py                            # AI metrics, labels, age groups
  calcs.py                                # Polars queries (no UI)
  charts.py                               # Chart style and employment line charts
  exposure_charts.py                      # AI exposure bar and radar charts
  tables.py                               # Great Tables rendering
  export.py                               # PNG, CSV, Parquet and Excel export
tests/                                    # Tests for the app and the dataset checks
data/
  daioe_scb_years_processed.parquet       # The app's dataset (updated by CI)
pipeline/                                 # Builds the dataset; each stage has its own packages
  scb/                                    # Yearly employment from the SCB API
  daioe/                                  # Adds the AI exposure scores and changes
  validate.py                             # Checks a new dataset has to pass
md_files/
  intro.md                                # Sidebar intro text
  about.md                                # About tab content
.github/workflows/                        # See below
```

## Automation

```mermaid
graph LR
    scb[pipeline/scb] --> daioe[pipeline/daioe] --> check[Checks and tests] --> main --> HF[Hugging Face Spaces]
```

| Workflow | Runs | What it does |
| --- | --- | --- |
| `pipeline.yml` | Daily, by hand, or when the pipeline changes on `main` | Pulls the SCB data, adds the DAIOE scores, checks the dataset with `pipeline/validate.py` and the app's tests, commits it if it changed, publishes the dataset releases and deploys |
| `tests.yml` | On pull requests and before every deployment | Runs the tests of the app and both pipeline stages |
| `sync_to_hub.yml` | On every push to `main`, and after `pipeline.yml` | Runs the tests, then syncs the app to the Hugging Face Space, which rebuilds it |
| `sync_brand.yml` | Daily | Copies the colors and logo from `ai-econ-lab/brand` |

To change something, work on a short-lived branch and open a pull request to `main`.

## About the Project

Developed by the [AI-Econ Lab](https://www.ai-econlab.com) as part of ongoing research into the intersection of artificial intelligence and labor markets.
