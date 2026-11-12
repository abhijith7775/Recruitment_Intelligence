"""Charts for the recruitment analytics module.

generate_charts() reads ONLY the KPI dictionary produced by kpi.calculate_kpis().
It never reads the CSV files, so chart numbers always match the KPI numbers.
It returns the file paths of the charts it actually created.
"""
import os

import matplotlib
matplotlib.use("Agg")  # draw to files only, no pop-up window
import matplotlib.pyplot as plt

STAGE_ORDER = ["New", "Screened", "Shortlisted", "Interviewed",
               "Offered", "Hired", "Rejected"]


def _save(fig, output_dir, filename):
    path = os.path.join(output_dir, filename)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def chart_applications_by_current_stage(kpi_data, output_dir):
    """Bar chart: number of unique applications at each current stage."""
    counts = kpi_data["applications_by_current_stage"]
    stages = [s for s in STAGE_ORDER if s in counts]
    values = [counts[s] for s in stages]
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(stages, values, color="#3b6ea5")
    ax.bar_label(bars)
    ax.set_title("Applications by Current Recruitment Stage")
    ax.set_xlabel("Current stage")
    ax.set_ylabel("Unique applications")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    return _save(fig, output_dir, "applications_by_current_stage.png")


def chart_applications_per_job(kpi_data, output_dir):
    """Bar chart: number of unique applications for each job."""
    per_job = kpi_data["unique_applications_per_job"]
    jobs = sorted(per_job)
    values = [per_job[j] for j in jobs]
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(jobs, values, color="#5a9e6f")
    ax.bar_label(bars)
    ax.set_title("Unique Applications per Job")
    ax.set_xlabel("Job ID")
    ax.set_ylabel("Unique applications")
    return _save(fig, output_dir, "applications_per_job.png")


def chart_stage_distribution(kpi_data, output_dir):
    """Horizontal bar chart: share (%) of applications at each current stage."""
    counts = kpi_data["applications_by_current_stage"]
    total = sum(counts.values())
    if total == 0:
        return None  # nothing to show; do not draw an empty chart
    stages = [s for s in STAGE_ORDER if s in counts]
    shares = [counts[s] / total * 100 for s in stages]
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.barh(stages[::-1], shares[::-1], color="#c27c3b")
    ax.bar_label(bars, fmt="%.1f%%")
    ax.set_title("Stage Distribution (% of Unique Applications)")
    ax.set_xlabel("Share of applications (%)")
    ax.set_xlim(0, max(shares) * 1.15)
    return _save(fig, output_dir, "stage_distribution.png")


def generate_charts(kpi_data, output_dir):
    """Create all available charts and return the list of file paths created.

    The activity-over-time chart is intentionally not produced yet: it waits
    until the event types are approved and activity.csv contains records.
    """
    if not isinstance(kpi_data, dict):
        raise TypeError("kpi_data must be the dictionary from calculate_kpis()")
    required = ["applications_by_current_stage", "unique_applications_per_job"]
    missing = [k for k in required if k not in kpi_data]
    if missing:
        raise ValueError(f"kpi_data is missing required keys: {missing}")
    os.makedirs(output_dir, exist_ok=True)
    paths = [
        chart_applications_by_current_stage(kpi_data, output_dir),
        chart_applications_per_job(kpi_data, output_dir),
        chart_stage_distribution(kpi_data, output_dir),
    ]
    return [p for p in paths if p]


if __name__ == "__main__":
    import sys
    from modules.analytics.kpi import load_csv, calculate_kpis
    folder = sys.argv[1] if len(sys.argv) > 1 else "data/raw"
    out = sys.argv[2] if len(sys.argv) > 2 else "outputs/analytics"
    data = {n: load_csv(f"{folder}/{n}.csv") for n in
            ["candidates", "jobs", "applications", "activity"]}
    kpis = calculate_kpis(data["candidates"], data["jobs"],
                          data["applications"], data["activity"])
    for p in generate_charts(kpis, out):
        print("Created:", p)
