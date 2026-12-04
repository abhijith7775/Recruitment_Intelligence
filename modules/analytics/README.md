# Recruitment Analytics Module

Owner: Abhishek | Task 02 | Branch: `feature/analytics`

Turns the shared recruitment data into KPIs, a data-inspection report and charts, and writes the
official contract output `outputs/analytics/analytics.json` (contract v0.1).
All numbers are calculated from the CSV files. Nothing is hardcoded, and the original
CSV files are never modified.

## Files

| File | Purpose |
|---|---|
| `kpi.py` | Loads CSVs, inspects data quality, calculates KPIs |
| `visualization.py` | Draws charts from the KPI dictionary |
| `analytics_service.py` | One function, `run_analytics()`, that runs everything |
| `../../docs/KPI_SPECIFICATION.md` | Definition of every KPI, rules and open questions |
| `../../tests/analytics/` | Automated tests |

## Requirements

- Python 3.10 or newer
- `pip install pandas matplotlib` (and `pytest` only if you want to run the tests)

## Input files

Place these in `data/raw/` (UTF-8 CSV, headers as in DATA_SCHEMA.md):

- `candidates.csv`
- `jobs.csv`
- `applications.csv` (stage history: one row per stage change)
- `activity.csv` (may be header-only until activity event types are approved)

## How to run

Run all commands from the project root folder.

**Run everything (recommended):**
```
python -m modules.analytics.analytics_service data/raw outputs/analytics
```
Creates `outputs/analytics/analytics.json` (follows `contracts/analytics/output.schema.json`) and three chart images.

**KPIs and inspection report only (printed in the terminal):**
```
python modules/analytics/kpi.py data/raw
```

**Charts only:**
```
python -m modules.analytics.visualization data/raw outputs/analytics
```

**Tests:**
```
python -m pytest tests/analytics
```

## Use from other code

```python
from modules.analytics.analytics_service import run_analytics, run_analytics_from_contract

# From CSV files
result = run_analytics("data/raw", "outputs/analytics")

# From the contract input JSON (contracts/analytics/input.schema.json)
result = run_analytics_from_contract(input_dict, "outputs/analytics")

result["output"]       # the contract envelope (same content as analytics.json)
result["output_file"]  # path of analytics.json
result["kpis"]         # simple KPI dictionary
result["inspection"]   # data-quality report
result["charts"]       # list of chart file paths
```

## Outputs

| File | Content |
|---|---|
| `analytics.json` | Official contract output: metrics, stage counts, data-quality notes, summary, errors |
| `applications_by_current_stage.png` | Bar chart of unique applications by current stage |
| `applications_per_job.png` | Bar chart of unique applications per job |
| `stage_distribution.png` | Share (%) of applications at each current stage |

## Key rules

- A row in `applications.csv` is a **stage record**, not an application.
- A **unique application** is one `(candidate_id, job_id)` pair.
- The **current stage** is the stage on the latest valid `stage_date` of that pair.
- Invalid records (unknown stage, bad date, missing ID) are excluded and reported.
- Missing values are never filled in or guessed.
- Activity KPIs are calculated only when `activity_approved=True` is passed (event vocabulary approved). Otherwise they are skipped and `analytics.json` says so.
- `analytics.json` is written to a temporary file and swapped in, so readers never see a half-written file.
- `status` is `partial_success` when invalid records were excluded; they are listed in `errors`.

## Errors

- A missing `candidates.csv`, `jobs.csv` or `applications.csv` raises `FileNotFoundError` naming the file.
- Invalid KPI input to the chart functions, or a malformed contract input, raises `TypeError` or `ValueError`.

## Not yet implemented

- Activity counts and the activity-over-time chart. They wait for approval of the event types.

## Testing note

`tests/analytics/schema_check.py` validates `analytics.json` against the contract schema. It uses the
`jsonschema` package if installed, otherwise a small built-in checker. For a full check run
`pip install jsonschema`.
