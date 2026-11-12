"""Single entry point for the analytics module.

Two ways in:
  run_analytics(data_dir, output_dir)        -> reads the four CSV files
  run_analytics_from_contract(input_dict)    -> takes the JSON input defined in
                                                contracts/analytics/input.schema.json

Both calculate the KPIs, draw charts and write the OFFICIAL output
`analytics.json`, which follows contracts/analytics/output.schema.json
(prototype contract v0.1). The JSON is written to a temporary file first and then
swapped in, so a reader never sees a half-written file.
"""
import json
import os
from datetime import datetime

import pandas as pd

from modules.analytics.kpi import (ALLOWED_STAGES, load_csv, inspect_data,
                                   calculate_kpis)
from modules.analytics.visualization import generate_charts

REQUIRED_FILES = ["candidates", "jobs", "applications"]
COLUMNS = {
    "candidates": ["candidate_id", "name", "email", "phone", "location",
                   "experience_years", "skills", "education", "source",
                   "application_date"],
    "jobs": ["job_id", "role", "required_skills", "min_experience", "max_experience"],
    "applications": ["candidate_id", "job_id", "stage", "stage_date", "recruiter_id"],
    "activity": ["candidate_id", "event_type", "event_date"],
}
SCHEMA_VERSION = "0.1"
CLOSED_SOURCES = ["matching", "duplicate_detection", "ai_automation"]


# ---------------------------------------------------------------- contract output
def _metric(name, label, value, description, sources, unit="count"):
    return {"metric_name": name, "label": label, "value": value, "unit": unit,
            "description": description, "source_modules": sources}


def build_contract_output(kpis, inspection, source_run_ids=None, run_id=None,
                          activity_approved=False):
    """Turn the KPI dictionary into the contract's output envelope."""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    run_id = run_id or "ANALYTICS-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    dp, apps = ["data_preparation"], ["data_preparation"]

    metrics = [
        _metric("candidate_total", "Total candidates", kpis["total_candidates"],
                "Distinct candidate IDs in the supplied candidate records.", dp),
        _metric("job_total", "Total jobs", kpis["total_jobs"],
                "Distinct job IDs in the supplied job records.", dp),
        _metric("candidates_with_applications", "Candidates with applications",
                kpis["candidates_with_applications"],
                "Candidates with at least one valid application stage record.", apps),
        _metric("candidates_without_applications", "Candidates without applications",
                kpis["candidates_without_applications"],
                "Candidates with no valid application stage record.", apps),
        _metric("application_stage_record_total", "Application stage records",
                kpis["total_stage_records"],
                "Rows in the application stage history. A row is one stage change, "
                "not one application.", apps),
        _metric("unique_application_total", "Unique applications",
                kpis["total_unique_applications"],
                "Distinct (candidate_id, job_id) pairs among valid stage records.", apps),
        _metric("shortlisted_candidates_current",
                "Candidates currently shortlisted",
                kpis["distinct_currently_shortlisted_candidates"],
                "Distinct candidates with an application whose current stage is Shortlisted.", apps),
        _metric("hired_candidates_current", "Candidates currently hired",
                kpis["distinct_currently_hired_candidates"],
                "Distinct candidates with an application whose current stage is Hired.", apps),
        _metric("shortlisted_candidates_ever", "Candidates ever shortlisted",
                kpis["distinct_ever_shortlisted_candidates"],
                "Distinct candidates with any Shortlisted stage record in their history.", apps),
        _metric("hired_candidates_ever", "Candidates ever hired",
                kpis["distinct_ever_hired_candidates"],
                "Distinct candidates with any Hired stage record in their history.", apps),
    ]
    for job_id, n in kpis["unique_applications_per_job"].items():
        metrics.append(_metric(
            f"unique_applications_{job_id}", f"Unique applications for {job_id}", n,
            f"Distinct candidates with an application to {job_id}.", apps))
    if kpis.get("activity_counts_by_event_type"):
        for event, n in kpis["activity_counts_by_event_type"].items():
            metrics.append(_metric(
                f"activity_{event}", f"Activity: {event}", n,
                f"Activity records with event_type '{event}'.", ["activity"]))

    stage_counts = [{"stage": s, "count": kpis["applications_by_current_stage"][s]}
                    for s in ALLOWED_STAGES]

    notes = ["Stage counts use the latest valid stage_date of each (candidate_id, job_id) "
             "pair. Earlier stage-history rows are kept but not counted as applications."]
    if not activity_approved:
        notes.append("Activity metrics are not calculated: the activity event_type "
                     "vocabulary is pending project-lead approval.")
    wo = kpis["candidates_without_applications"]
    if wo:
        notes.append(f"{wo} candidate(s) have no application records; they count in "
                     "total candidates but not in any application metric.")
    for table, cols in inspection["missing_values"].items():
        if cols:
            notes.append(f"Missing values in {table}: " +
                         ", ".join(f"{c} ({n})" for c, n in cols.items()) +
                         ". Missing values were not filled in.")
    if inspection.get("tied_latest_stage_dates"):
        notes.append(f"{inspection['tied_latest_stage_dates']} application(s) have tied "
                     "latest stage dates; the later pipeline stage was used.")

    errors = []
    for code, key in [("INVALID_STAGE", "invalid_stages"),
                      ("UNKNOWN_CANDIDATE_ID", "unknown_candidate_ids"),
                      ("UNKNOWN_JOB_ID", "unknown_job_ids")]:
        for value in inspection[key]:
            errors.append({"code": code, "message": f"Excluded from metrics: {value}",
                           "record_id": str(value), "field": None})
    if inspection["invalid_stage_dates"]:
        errors.append({"code": "INVALID_STAGE_DATE",
                       "message": f"{inspection['invalid_stage_dates']} stage record(s) "
                                  "with an invalid date were excluded from metrics.",
                       "record_id": None, "field": "stage_date"})

    source_run_ids = {k: (source_run_ids or {}).get(k) for k in CLOSED_SOURCES}
    return {
        "module": "analytics", "schema_version": SCHEMA_VERSION, "run_id": run_id,
        "status": "partial_success" if errors else "success", "created_at": now,
        "data": {"generated_at": now, "metrics": metrics,
                 "application_stage_counts": stage_counts,
                 "data_quality_notes": notes, "source_run_ids": source_run_ids},
        "summary": {"candidate_count": kpis["total_candidates"],
                    "job_count": kpis["total_jobs"],
                    "application_event_count": kpis["total_stage_records"],
                    "metric_count": len(metrics)},
        "errors": errors,
    }


def write_json_atomic(path, obj):
    """Write via a temporary file, then swap it in (contract rule for official outputs)."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str)
    os.replace(tmp, path)


# ---------------------------------------------------------------- shared pipeline
def _finish(candidates, jobs, applications, activity, output_dir,
            source_run_ids, activity_approved, run_id):
    inspection = inspect_data(candidates, jobs, applications, activity)
    kpis = calculate_kpis(candidates, jobs, applications, activity,
                          activity_approved=activity_approved)
    os.makedirs(output_dir, exist_ok=True)
    charts = generate_charts(kpis, output_dir)
    output = build_contract_output(kpis, inspection, source_run_ids, run_id,
                                   activity_approved)
    official = os.path.join(output_dir, "analytics.json")
    write_json_atomic(official, output)
    return {"output": output, "inspection": inspection, "kpis": kpis,
            "charts": charts, "output_file": official}


# ---------------------------------------------------------------- entry points
def run_analytics(data_dir="data/raw", output_dir="outputs/analytics",
                  activity_approved=False, run_id=None):
    """Read the four CSV files, run everything, write analytics.json and charts."""
    missing = [n for n in REQUIRED_FILES
               if not os.path.exists(os.path.join(data_dir, f"{n}.csv"))]
    if missing:
        raise FileNotFoundError(f"Missing required CSV file(s) in '{data_dir}': {missing}")
    candidates = load_csv(os.path.join(data_dir, "candidates.csv"))
    jobs = load_csv(os.path.join(data_dir, "jobs.csv"))
    applications = load_csv(os.path.join(data_dir, "applications.csv"))
    path = os.path.join(data_dir, "activity.csv")
    activity = load_csv(path) if os.path.exists(path) else None
    return _finish(candidates, jobs, applications, activity, output_dir,
                   None, activity_approved, run_id)


def run_analytics_from_contract(input_data, output_dir="outputs/analytics",
                                activity_approved=False, run_id=None):
    """Run from the JSON input defined in contracts/analytics/input.schema.json."""
    if not isinstance(input_data, dict):
        raise TypeError("input_data must be a dictionary (analytics input contract)")
    missing = [k for k in ["candidates", "jobs", "applications", "activity"]
               if k not in input_data]
    if missing:
        raise ValueError(f"Analytics input is missing required key(s): {missing}")
    frames = {name: pd.DataFrame(input_data[name], columns=None)
              .reindex(columns=COLUMNS[name]) for name in COLUMNS}
    source_run_ids = {}
    for module in CLOSED_SOURCES:
        out = input_data.get(f"{module}_output")
        source_run_ids[module] = out.get("run_id") if isinstance(out, dict) else None
    return _finish(frames["candidates"], frames["jobs"], frames["applications"],
                   frames["activity"], output_dir, source_run_ids,
                   activity_approved, run_id)


if __name__ == "__main__":
    import sys
    result = run_analytics(*(sys.argv[1:3]))
    print("Official output:", result["output_file"], "| status:", result["output"]["status"])
    for c in result["charts"]:
        print("Chart:", c)
