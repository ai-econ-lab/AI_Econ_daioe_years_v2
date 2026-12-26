This dashboard brings together yearly employment statistics from Statistics Sweden (SCB) and AI-exposure scores from the DAIOE framework to support research into how AI may be reshaping labor market outcomes across Swedish occupations.

---

### Data Sources

| Source | Description |
|---|---|
| [Swedish Occupational Register, SCB](https://www.scb.se/en/finding-statistics/statistics-by-subject-area/labour-market/labour-force-supply/the-swedish-occupational-register-with-statistics/) | Yearly employment counts and year-over-year changes by occupation, gender, and age group |
| [DAIOE Framework](https://ai-econlab.com/daioe/) | Data-driven AI Occupational Exposure scores across multiple AI capability sub-domains |

---

### Coverage

- **Geography**: Sweden (national totals)
- **Occupation levels**: SSYK 2012, all four levels (SSYK1 major groups through SSYK4 unit groups), excluding the military
- **Time range**: {YEAR_MIN} to {YEAR_MAX}, updated annually
- **Ages**: 16 to 64 in the charts and tables; the Download tab also has ages 65 to 69
- **Employment unit**: absolute headcount (e.g. 150,000 = 150,000 people)
- **Who is counted**: employees with a known occupation. Sole traders are not included (about 148,000 people aged 16 to 64 in 2024)

---

### Key Concepts

**SSYK 2012**
The Swedish Standard Classification of Occupations (2012 edition). Organizes all occupations into four hierarchical levels:

| Level | Description | In this dashboard |
|---|---|---|
| SSYK1 | Major groups (1-digit) | 9 categories |
| SSYK2 | Sub-major groups (2-digit) | 43 categories |
| SSYK3 | Minor groups (3-digit) | 145 categories |
| SSYK4 | Unit groups (4-digit) | 426 categories |

**DAIOE: AI Exposure Scores**
Data-driven AI Occupational Exposure scores quantify how strongly the tasks within an occupation may be affected by different AI capabilities. Scores are computed across multiple sub-domains (e.g. language, vision, reasoning) and aggregated as weighted averages at the occupation level.

**Percentile Rank**
Shows where an occupation sits relative to all others on a given sub-domain. A percentile rank of 80 means the occupation scores higher than 80% of all occupations; it is a relative, not absolute, measure.

**Exposure Level**
An ordinal scale from 1 (Very Low) to 5 (Very High) summarizing the weighted-average AI exposure score for a sub-domain. Used for quick comparisons; the underlying index score provides more precision.

**Employment Change**
Year-over-year or multi-year percentage change computed from absolute employment counts. Positive values indicate growth; negative values indicate decline. Changes are computed from aggregated employment counts and absolute changes, not by averaging gender- or age-group-specific percentage rates.

**Age Groups**
Employment is broken down by seven age bands: Early Career 1 (16-24), Early Career 2 (25-29), Developing (30-34), Mid-Career 1 (35-39), Mid-Career 1 (40-44), Mid-Career 2 (45-49), and Senior (50-64).

---

### Caveats

- **Ages 65 to 69**: SCB reports this age band only from 2023. The charts and tables leave it out so that all years cover the same ages. In the Download tab it is part of Senior (50+), so totals for that group are not comparable between 2022 and 2023.
- **Break in 2023**: from 2023, SCB estimates the occupation of people whose occupation was missing. The group without a known occupation fell from about 258,000 people in 2022 to 27,000 in 2023. Most of the growth between those two years therefore reflects better coverage, not new jobs: for ages 16 to 64, the total in this dashboard grows by 5.6%, but only by 0.5% when people without a known occupation are counted in both years. This also affects 3-year and 5-year changes that span 2023.
- **Break in 2019**: SCB changed the source and method it uses to decide who is employed, and advises against comparing 2019 with earlier years. This also affects 3-year and 5-year changes that span 2019.
- **Change of source in 2020**: SCB moved from one employment register (RAMS) to another (BAS), which may affect comparisons across that year.
- **AI scores after {LAST_AI_YEAR}**: {LAST_AI_YEAR} is the last year with DAIOE scores. Later years repeat the {LAST_AI_YEAR} scores.
- **Occupations without AI scores**: a few occupations, such as Legislators, have no DAIOE score. The charts say so instead of showing zero.
- AI exposure measures potential task-level exposure to AI capabilities. It is not a prediction of employment decline, job loss, or automation outcomes.
- Year-over-year employment changes may reflect economic cycles, policy changes, survey revisions, or occupational reclassifications unrelated to AI adoption.
- Percentile ranks are relative to other occupations in the dataset. A high rank does not imply a high absolute exposure score, and rankings may shift as new occupations or years are added.
- At SSYK4, many unit groups have small employment counts; year-over-year changes may be volatile.
- The 3-year and 5-year change figures compare the current year against three or five years prior. They will be null for occupations with insufficient history.

---

### About the Project

This tool is developed by the [AI-Econ Lab](https://www.ai-econlab.com) as part of ongoing research into the intersection of artificial intelligence and labor markets. For questions or collaboration, please visit [ai-econlab.com](https://www.ai-econlab.com).
