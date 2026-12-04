import os
import tempfile
from modules.analytics.visualization import generate_charts

KPIS = {
    "applications_by_current_stage": {"New": 9, "Screened": 5, "Shortlisted": 2,
                                      "Interviewed": 1, "Offered": 0, "Hired": 0, "Rejected": 1},
    "unique_applications_per_job": {"J001": 8, "J002": 10},
}

def test_charts_are_created():
    with tempfile.TemporaryDirectory() as d:
        paths = generate_charts(KPIS, d)
        assert len(paths) == 3
        assert all(os.path.exists(p) and os.path.getsize(p) > 0 for p in paths)

def test_missing_keys_raise_clear_error():
    with tempfile.TemporaryDirectory() as d:
        try:
            generate_charts({}, d)
        except ValueError:
            return
        raise AssertionError("expected ValueError")

def test_zero_applications_skips_distribution_chart():
    kpis = {"applications_by_current_stage": {"New": 0}, "unique_applications_per_job": {}}
    with tempfile.TemporaryDirectory() as d:
        paths = generate_charts(kpis, d)
        assert not any("stage_distribution" in p for p in paths)
