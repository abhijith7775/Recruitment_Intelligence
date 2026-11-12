# KPI Specification (Draft v0.2, Milestone 1)

Owner: Abhishek | Cross-checked against Task01_report.md (counts match) | Module: `modules/analytics/` | Status: **for reviewer approval**

## 1. Key definitions

| Term | Definition |
|---|---|
| Stage record | One row in `applications.csv`. It is a stage transition, not an application. |
| Unique application | One distinct `(candidate_id, job_id)` pair. |
| Current stage | The stage on the latest valid `stage_date` for a unique application. |
| Valid record | Has an allowed stage (New, Screened, Shortlisted, Interviewed, Offered, Hired, Rejected), a valid `YYYY-MM-DD` date, and non-missing `candidate_id` and `job_id`. |

Rules:
- Invalid records are **excluded from calculations and reported**, never silently fixed.
- If two records of one application share the latest date, the stage further along the pipeline order wins, and the tie is reported.
- Missing values are never filled or guessed.
- Source CSV files are never modified. All work uses copies.

## 2. KPIs

| # | KPI | Formula | Source |
|---|---|---|---|
| 1 | Total candidates | Count of distinct `candidate_id` | candidates.csv |
| 2 | Total jobs | Count of distinct `job_id` | jobs.csv |
| 2a | Candidates with / without applications | Candidates whose ID appears (or does not) in valid application records | candidates.csv, applications.csv |
| 3 | Total stage records | Row count | applications.csv |
| 4 | Total unique applications | Count of distinct (candidate_id, job_id) among valid records | applications.csv |
| 5 | Unique applications per job | Unique applications grouped by `job_id` | applications.csv |
| 6 | Applications by current stage | Unique applications grouped by current stage (all 7 stages shown, zeros included) | applications.csv |
| 7 | Distinct shortlisted candidates | Distinct `candidate_id` whose current stage is Shortlisted (see open question Q1) | applications.csv |
| 8 | Distinct hired candidates | Distinct `candidate_id` whose current stage is Hired | applications.csv |
| 9 | Activity counts by event type | Count of rows grouped by `event_type` | activity.csv |

KPI 9 is **not calculated** until the allowed `event_type` values are approved. The code only calculates it when called with `activity_approved=True`; until then it returns `None` and `analytics.json` says so in `data_quality_notes`. The repo's data-preparation summary lists the vocabulary as pending project-lead approval (6 event types currently present).

## 3. Preliminary results (provisional dataset from Adhil)

| KPI | Value |
|---|---|
| Total candidates | 73 |
| Candidates with / without applications | 15 / 58 |
| Total jobs | 2 |
| Stage records | 29 |
| Unique applications | 18 |
| Unique applications per job | J001: 8, J002: 10 |
| Current stage | New 9, Screened 5, Shortlisted 2, Interviewed 1, Offered 0, Hired 0, Rejected 1 |
| Distinct shortlisted candidates | 2 (currently) / 2 (ever) |
| Distinct hired candidates | 0 |
| Activity counts | Not calculated: `activity.csv` now has 79 rows, but the event_type vocabulary is still pending approval |

## 4. Data inspection findings

**Dataset update (repo `data/raw`, 73 candidates):** 58 candidates have no application records (50 PDF_Upload candidates plus 8 others). Counts in this document use the repo files. Cross-check: `activity.csv` holds 18 `application_submitted` and 2 `candidate_shortlisted` events, matching 18 unique applications and 2 shortlisted candidates.


No structural errors: no duplicate IDs, invalid stages, invalid dates or unknown candidate/job IDs. No exact duplicate stage records and no date ties.

Data-quality observations (reported, not fixed):
- C009: `experience_years` blank.
- C010: `skills` blank.
- C014: `email` and `phone` blank.
- C004 and C005 share the email `maya.nair@example.com`, and C007 and C008 share the phone `+910000000007`. Task01_report.md (Adhil's validation report) says these are **intentional test cases** for the duplicate-detection module (Rahul). They are not analytics issues and do not change any KPI.
- The blank values above (C009, C010, C014) are not mentioned in Task01_report.md. They look like deliberate missing-data test cases, but this is **to be confirmed with Adhil**.
- `candidates.csv` has a `phone` column that is not in the earlier team guide (please confirm against DATA_SCHEMA.md v1.1).
- Files begin with a BOM character. The loader handles it with `utf-8-sig`.
- The dataset is small (15 candidates, 2 jobs) versus the 30-50 and 3-5 planned. No Offered or Hired records exist, so those KPIs are 0.
- Several candidates (e.g. C001, C006) apply to more than one job, so unique applications (18) exceed candidates (15).

## 5. Open questions for the reviewer

- **Q1.** Should "distinct shortlisted candidates" mean currently at Shortlisted, or ever reached Shortlisted? Both are calculated; they match on this dataset but may differ later.
- **Q2.** Is the tie rule (later pipeline stage wins) acceptable?
- **Q3.** Should Rejected applications count in "applications per job"? Currently yes.

## 6. Mapping to the JSON contract (`contracts/analytics/output.schema.json`, v0.1)

The official output is `outputs/analytics/analytics.json`, written with the shared envelope
(`module`, `schema_version`, `run_id`, `status`, `created_at`, `data`, `summary`, `errors`).

| KPI | Where it appears |
|---|---|
| 1, 2, 2a, 3, 4, 7, 8 | `data.metrics[]` (`candidate_total`, `job_total`, `candidates_with_applications`, `candidates_without_applications`, `application_stage_record_total`, `unique_application_total`, `shortlisted_candidates_current`, `hired_candidates_current`; the "ever" variants are also included) |
| 5 | `data.metrics[]`, one metric per job (`unique_applications_J001`, ...) |
| 6 | `data.application_stage_counts[]` (all 7 stages, current-stage interpretation) |
| 9 | `data.metrics[]` as `activity_<event_type>`, only after approval |
| Summary | `summary.candidate_count`, `job_count`, `application_event_count` (= stage records), `metric_count` |
| Limits and caveats | `data.data_quality_notes[]` |
| Invalid records | `errors[]` and `status = partial_success` |
| Other modules' run IDs | `data.source_run_ids` (null until those modules run) |

The module accepts either the four CSV files or the contract input JSON
(`contracts/analytics/input.schema.json`).

## 7. Open question added

- **Q4.** `application_event_count` in the contract summary is filled with the number of stage records (29), not unique applications (18). Is that the intended meaning?
