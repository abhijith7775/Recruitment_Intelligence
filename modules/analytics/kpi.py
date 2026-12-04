"""Recruitment KPIs (Milestone 1: inspection, counts, unique applications, current stage).

Key idea: applications.csv stores STAGE HISTORY. One row = one stage-transition
record, NOT one application. A unique application is a (candidate_id, job_id) pair.
Its current stage is the stage on its latest valid stage_date.
Nothing here is hardcoded: every number is calculated from the DataFrames.
"""
import pandas as pd

ALLOWED_STAGES = ["New", "Screened", "Shortlisted", "Interviewed",
                  "Offered", "Hired", "Rejected"]


def load_csv(path):
    """Read a CSV as text (utf-8-sig strips the BOM Excel adds to headers)."""
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str)


def inspect_data(candidates, jobs, applications, activity=None):
    """Report data problems. Reports only: never fixes or drops anything."""
    report = {"row_counts": {"candidates": len(candidates), "jobs": len(jobs),
                             "applications_records": len(applications),
                             "activity": 0 if activity is None else len(activity)}}
    report["missing_values"] = {
        t: {c: int(n) for c, n in df.isna().sum().items() if n}
        for t, df in [("candidates", candidates), ("jobs", jobs),
                      ("applications", applications)]}
    report["duplicate_candidate_ids"] = int(candidates["candidate_id"].duplicated().sum())
    report["duplicate_job_ids"] = int(jobs["job_id"].duplicated().sum())
    report["invalid_stages"] = applications.loc[
        ~applications["stage"].isin(ALLOWED_STAGES), "stage"].unique().tolist()
    dates = pd.to_datetime(applications["stage_date"], errors="coerce", format="%Y-%m-%d")
    report["invalid_stage_dates"] = int(dates.isna().sum())
    report["unknown_candidate_ids"] = applications.loc[
        ~applications["candidate_id"].isin(candidates["candidate_id"]), "candidate_id"].unique().tolist()
    report["unknown_job_ids"] = applications.loc[
        ~applications["job_id"].isin(jobs["job_id"]), "job_id"].unique().tolist()
    report["tied_latest_stage_dates"] = count_tied_latest_dates(applications)
    return report


def count_tied_latest_dates(applications):
    """Number of applications whose latest date is shared by 2+ different stage records."""
    df = valid_stage_records(applications)
    if df.empty:
        return 0
    latest = df.groupby(["candidate_id", "job_id"])["stage_date"].transform("max")
    at_latest = df[df["stage_date"] == latest]
    sizes = at_latest.groupby(["candidate_id", "job_id"])["stage"].nunique()
    return int((sizes > 1).sum())


def valid_stage_records(applications):
    """Keep only records with an allowed stage, a valid date and no missing IDs."""
    df = applications.copy()
    df["stage_date"] = pd.to_datetime(df["stage_date"], errors="coerce", format="%Y-%m-%d")
    ok = (df["stage"].isin(ALLOWED_STAGES) & df["stage_date"].notna()
          & df["candidate_id"].notna() & df["job_id"].notna())
    return df[ok]


def current_applications(applications):
    """One row per unique application (candidate_id + job_id) at its latest stage.

    If two records share the latest date, the one further along ALLOWED_STAGES
    order wins (documented tie rule), and the pair is reported as a tie.
    """
    df = valid_stage_records(applications)
    df = df.assign(_rank=df["stage"].map({s: i for i, s in enumerate(ALLOWED_STAGES)}))
    df = df.sort_values(["stage_date", "_rank"])
    return df.groupby(["candidate_id", "job_id"], as_index=False).tail(1).drop(columns="_rank")


def calculate_kpis(candidates, jobs, applications, activity=None, activity_approved=False):
    """Return a dict of KPIs.

    Activity KPIs are calculated only when activity_approved=True, i.e. once the
    project lead has approved the event_type vocabulary AND activity has records.
    """
    valid = valid_stage_records(applications)
    current = current_applications(applications)
    kpis = {
        "total_candidates": int(candidates["candidate_id"].nunique()),
        "total_jobs": int(jobs["job_id"].nunique()),
        "candidates_with_applications": int(
            candidates["candidate_id"].isin(valid["candidate_id"]).sum()),
        "candidates_without_applications": int(
            (~candidates["candidate_id"].isin(valid["candidate_id"])).sum()),
        "total_stage_records": int(len(applications)),
        "total_unique_applications": int(len(current)),
        "unique_applications_per_job": current["job_id"].value_counts().sort_index().to_dict(),
        "applications_by_current_stage": {
            s: int((current["stage"] == s).sum()) for s in ALLOWED_STAGES},
        # People who are AT Shortlisted / Hired right now:
        "distinct_currently_shortlisted_candidates": int(
            current.loc[current["stage"] == "Shortlisted", "candidate_id"].nunique()),
        "distinct_currently_hired_candidates": int(
            current.loc[current["stage"] == "Hired", "candidate_id"].nunique()),
        # People who EVER reached the stage (history):
        "distinct_ever_shortlisted_candidates": int(
            valid.loc[valid["stage"] == "Shortlisted", "candidate_id"].nunique()),
        "distinct_ever_hired_candidates": int(
            valid.loc[valid["stage"] == "Hired", "candidate_id"].nunique()),
    }
    if activity_approved and activity is not None and len(activity) > 0:
        kpis["activity_counts_by_event_type"] = activity["event_type"].value_counts().to_dict()
    else:
        kpis["activity_counts_by_event_type"] = None  # waiting for approval / data
    return kpis


if __name__ == "__main__":
    import json, sys
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    c, j, a, act = (load_csv(f"{folder}/{n}.csv") for n in
                    ["candidates", "jobs", "applications", "activity"])
    print(json.dumps(inspect_data(c, j, a, act), indent=2))
    print(json.dumps(calculate_kpis(c, j, a, act), indent=2, default=str))
