import pandas as pd
from modules.analytics.kpi import calculate_kpis, current_applications

def _frames():
    cand = pd.DataFrame({"candidate_id": ["C001", "C002"]})
    jobs = pd.DataFrame({"job_id": ["J001"]})
    apps = pd.DataFrame({
        "candidate_id": ["C001", "C001", "C001", "C002", "C002"],
        "job_id": ["J001"] * 5,
        "stage": ["New", "Screened", "Shortlisted", "New", "BadStage"],
        "stage_date": ["2026-10-01", "2026-10-02", "2026-10-03", "2026-10-01", "2026-10-05"],
        "recruiter_id": ["R1"] * 5})
    return cand, jobs, apps

def test_stage_records_are_not_applications():
    cand, jobs, apps = _frames()
    k = calculate_kpis(cand, jobs, apps)
    assert k["total_stage_records"] == 5
    assert k["total_unique_applications"] == 2

def test_current_stage_uses_latest_valid_record():
    cand, jobs, apps = _frames()
    cur = current_applications(apps).set_index("candidate_id")["stage"]
    assert cur["C001"] == "Shortlisted"
    assert cur["C002"] == "New"          # invalid later record ignored

def test_no_activity_means_no_activity_kpi():
    cand, jobs, apps = _frames()
    assert calculate_kpis(cand, jobs, apps)["activity_counts_by_event_type"] is None
