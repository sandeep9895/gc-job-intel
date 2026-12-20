# 07 - Orchestration with Cloud Composer

Status: **run and verified in Cloud Composer 3 (Airflow 2.11.1, small environment, us-central1). Environment deleted afterwards.**

Results (measured, 2026-12-09):

| Check | Result |
| --- | --- |
| Scheduled and manual runs | 2 runs succeeded |
| Backfill of 3 dates (Dec 4-6, snapshot dates Dec 5-7) | 18 of 18 tasks succeeded, 0 failed |
| `compare_snapshots.sql` for Dec 5, 6, 7, 9 | 12 of 12 rows MATCH (High 1, Medium 1, Low 99 each date); no rows missing on either side |
| Cleanup | Environment and its bucket deleted; `composer environments list` shows 0 items |

Run-date note: the DAG runs at 05:00 UTC and uses the end of the data interval as the
snapshot date, so the run with logical date 2026-12-08 writes the 2026-12-09 snapshot.

DAG: `load_raw -> build_curated -> data_quality_checks -> score_postings -> daily_snapshot -> notify`

| Choice | Why |
| --- | --- |
| Separate `_airflow` / `_composer` tables | The existing tables are not overwritten during testing |
| Quality checks before scoring and snapshot | Bad data stops before results are published |
| Score only, no nightly training | The source file is static; a new model would break the comparison |
| Snapshot filtered by first `sent_at` | A past date can be rebuilt |
| `notify` writes a log line | Real alerting is Module 9 |

Found before the first Composer run: the date filter dropped one row with no `sent_at`
(job_id 2, "Stream Test Analyst", a manual test message), giving 100 postings against
the scheduled query's 101 for 2026-12-07. The DAG now keeps untimestamped rows.
The test record is still in the data and in both counts.

Limit: the stream has had little or no new data since early November, so recent
backfill dates are expected to give identical counts. Matching them shows the DAG
agrees with the scheduled query, not that the date filter handles changing data.

Verify with `compare_snapshots.sql`. Composer cannot be stopped, only deleted, and it bills
while it exists, so the environment was deleted after the checks. Deleting it leaves its
storage bucket behind, which has to be removed separately.

Scheduled query or Airflow: the scheduled query is enough for one SQL statement on a
timer. Airflow earns its cost when there are several dependent steps, retries,
data-quality gates, backfills and per-task visibility. This pipeline has those, but the
Composer environment costs money while it runs, so it is a design choice, not a free upgrade.
