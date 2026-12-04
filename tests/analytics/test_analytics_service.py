import json
import os
import tempfile
from modules.analytics.analytics_service import (run_analytics,
                                                 run_analytics_from_contract)
from tests.analytics.schema_check import validation_errors

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUT_SCHEMA = os.path.normpath(os.path.join(HERE, "..", "..", "contracts",
                                              "analytics", "output.schema.json"))

FILES = {
    "candidates": "candidate_id,name,email\nC001,A,a@x.com\nC002,B,b@x.com\nC003,C,c@x.com\n",
    "jobs": "job_id,role\nJ001,Dev\n",
    "applications": ("candidate_id,job_id,stage,stage_date,recruiter_id\n"
                     "C001,J001,New,2026-10-01,R1\nC001,J001,Screened,2026-10-02,R1\n"
                     "C002,J001,New,2026-10-03,R1\n"),
    "activity": ("candidate_id,event_type,event_date\n"
                 "C001,application_submitted,2026-10-01\n"),
}


def _write(d, skip=()):
    for name, text in FILES.items():
        if name not in skip:
            with open(os.path.join(d, f"{name}.csv"), "w", encoding="utf-8-sig") as f:
                f.write(text)


def test_full_run_writes_official_contract_output():
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data)
        r = run_analytics(data, out)
        saved = json.load(open(r["output_file"]))
        assert os.path.basename(r["output_file"]) == "analytics.json"
        assert saved["module"] == "analytics" and saved["schema_version"] == "0.1"
        assert saved["summary"]["candidate_count"] == 3
        assert saved["summary"]["application_event_count"] == 3   # stage records
        counts = {c["stage"]: c["count"] for c in saved["data"]["application_stage_counts"]}
        assert counts["Screened"] == 1 and counts["New"] == 1
        assert len(r["charts"]) == 3
        assert not os.path.exists(r["output_file"] + ".tmp")


def test_output_matches_contract_schema():
    if not os.path.exists(OUTPUT_SCHEMA):
        return  # schema only exists inside the team repo
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data)
        saved = json.load(open(run_analytics(data, out)["output_file"]))
        assert validation_errors(saved, OUTPUT_SCHEMA) == []


def test_activity_is_not_calculated_until_approved():
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data)
        r = run_analytics(data, out)
        assert r["kpis"]["activity_counts_by_event_type"] is None
        names = [m["metric_name"] for m in r["output"]["data"]["metrics"]]
        assert not any(n.startswith("activity_") for n in names)
        assert any("pending" in n for n in r["output"]["data"]["data_quality_notes"])
        r2 = run_analytics(data, out, activity_approved=True)
        assert r2["kpis"]["activity_counts_by_event_type"] == {"application_submitted": 1}


def test_missing_activity_file_is_ok():
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data, skip=("activity",))
        assert run_analytics(data, out)["kpis"]["activity_counts_by_event_type"] is None


def test_missing_required_file_raises_clear_error():
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data, skip=("applications",))
        try:
            run_analytics(data, out)
        except FileNotFoundError as e:
            assert "applications" in str(e)
            return
        raise AssertionError("expected FileNotFoundError")


def test_invalid_records_give_partial_success():
    with tempfile.TemporaryDirectory() as data, tempfile.TemporaryDirectory() as out:
        _write(data)
        with open(os.path.join(data, "applications.csv"), "a") as f:
            f.write("C002,J001,Flying,2026-10-04,R1\n")
        r = run_analytics(data, out)
        assert r["output"]["status"] == "partial_success"
        assert r["output"]["errors"][0]["code"] == "INVALID_STAGE"
        assert r["kpis"]["total_unique_applications"] == 2  # bad record excluded


def test_run_from_contract_json_input():
    contract_input = {
        "candidates": [{"candidate_id": "C001", "name": "A", "email": None, "phone": None,
                        "location": None, "experience_years": 3, "skills": ["python"],
                        "education": None, "source": None, "application_date": None}],
        "jobs": [{"job_id": "J001", "role": "Dev", "required_skills": ["python"],
                  "min_experience": 1, "max_experience": 5}],
        "applications": [
            {"candidate_id": "C001", "job_id": "J001", "stage": "New",
             "stage_date": "2026-10-01", "recruiter_id": None},
            {"candidate_id": "C001", "job_id": "J001", "stage": "Hired",
             "stage_date": "2026-10-09", "recruiter_id": None}],
        "activity": [], "matching_output": {"run_id": "MATCH001"},
        "duplicate_detection_output": None, "ai_automation_output": None}
    with tempfile.TemporaryDirectory() as out:
        r = run_analytics_from_contract(contract_input, out)
        assert r["kpis"]["total_unique_applications"] == 1
        assert r["kpis"]["distinct_currently_hired_candidates"] == 1
        assert r["output"]["data"]["source_run_ids"]["matching"] == "MATCH001"


def test_empty_contract_input_does_not_crash():
    empty = {"candidates": [], "jobs": [], "applications": [], "activity": []}
    with tempfile.TemporaryDirectory() as out:
        r = run_analytics_from_contract(empty, out)
        assert r["output"]["summary"]["candidate_count"] == 0


def test_bad_contract_input_raises():
    for bad in ("text", {"candidates": []}):
        try:
            run_analytics_from_contract(bad, tempfile.gettempdir())
        except (TypeError, ValueError):
            continue
        raise AssertionError("expected an error")
