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

An interactive dashboard that brings together yearly employment statistics from Statistics Sweden (SCB) and AI-exposure scores from the DAIOE framework. Built to support research into how AI may be reshaping labour market outcomes across Swedish occupations at all four SSYK 2012 levels.

## Features

**Single Occupation**
Inspect one occupation at a time. View a scrolling ribbon of all occupations at the selected SSYK level, employment value boxes (1/3/5-year change, all sexes), an AI exposure bar chart ranked by percentile across sub-domains, and two employment trend charts (percentage change and absolute headcount) broken down by age group. An optional sex overlay appends per-sex lines alongside the aggregate series.

**Compare Occupations**
Select up to five occupations side by side, with support for cross-level comparison via "All Levels" mode. Includes a summary table with employment and percentage changes, a radar chart comparing AI percentile scores across sub-domains, and a combined annual employment change line chart.

**Download Data**
Filter by SSYK level, year range, sex, age group, and occupation, then export the underlying row-level data as CSV, Parquet, or Excel.

**About**
Data sources, key concept definitions, SSYK level descriptions, DAIOE sub-domain coverage, and caveats.

## Data Sources

| Source | Description |
| --- | --- |
| [Swedish Occupational Register, SCB](https://www.scb.se/en/finding-statistics/statistics-by-subject-area/labour-market/labour-force-supply/the-swedish-occupational-register-with-statistics/) | Yearly employment counts and changes by occupation, sex, and age group |
| [DAIOE Framework](https://www.ai-econlab.com/ai-exposure-daioe) | Data-driven AI Occupational Exposure scores across multiple AI capability sub-domains |

**Coverage:** Sweden, SSYK 2012 levels 1–4 (major groups through detailed units), updated yearly.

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
- **Docker** for containerised deployment on Hugging Face Spaces

## Local Development

```bash
# Install dependencies
uv sync

# Run the app with auto-reload
uv run shiny run app.py --reload

# Lint and format
uv tool run ruff check src/ app.py
uv tool run ruff format src/ app.py

# Build and run the Docker image
docker build -t ai-econ-daioe-years .
docker run --rm -p 7860:7860 ai-econ-daioe-years
```

## Project Structure

```
app.py                                    # Shiny Express app (UI + reactive graph)
src/
  data.py                                 # Parquet scan, input choices, markdown loading
  constants.py                            # METRICS dict, AI column lists, exposure labels
  calcs.py                                # Pure Polars query functions (no UI)
  visuals.py                              # Plotly figure builders and occupation ribbon
  utils.py                                # Great Tables rendering and download helpers
css/
  ticker.css                              # Occupation ribbon / ticker styles
data/
  daioe_scb_years_processed.parquet       # Runtime dataset (auto-updated by CI)
scripts/
  validate.py                             # Dataset checks run by CI before promotion
md_files/
  intro.md                                # Sidebar intro text
  about.md                                # About tab content
.github/workflows/                        # CI pipeline (see below)
```

## CI Pipeline

```mermaid
graph LR
    scb_pull --> daioe_pull --> development --> main --> HF[Hugging Face Spaces]
```

Each stage runs on push, daily cron at 00:00 UTC, or manual `workflow_dispatch`.

| Stage | Workflow | What it does |
| --- | --- | --- |
| `scb_pull` | `01_scb_pull_to_daioe_pull.yml` | Fetches SCB yearly employment data and publishes it to the `pipeline-data-latest` release |
| `daioe_pull` | `02_daioe_pull_to_development.yml` | Merges DAIOE AI-exposure scores, produces `daioe_scb_years_processed.parquet`, publishes it to the same release and commits it to `development` |
| `development` | `03_development_to_main.yml` | Checks the dataset with `scripts/validate.py`, promotes all deploy files to `main`, and publishes the dataset releases |
| `main` | `sync_to_hub.yml` | Syncs `main` to the Hugging Face Space, triggering a Docker rebuild |

## About the Project

Developed by the [AI-Econ Lab](https://www.ai-econlab.com) as part of ongoing research into the intersection of artificial intelligence and labour markets.
