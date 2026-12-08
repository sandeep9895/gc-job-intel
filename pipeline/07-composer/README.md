# 07 - Orchestration with Cloud Composer

Status: **code written, not yet run in Composer.**

DAG: `load_raw -> build_curated -> data_quality_checks -> score_postings -> daily_snapshot -> notify`

| Choice | Why |
| --- | --- |
| Separate `_airflow` / `_composer` tables | The existing tables are not overwritten during testing |
| Quality checks before scoring and snapshot | Bad data stops before results are published |
| Score only, no nightly training | The source file is static; a new model would break the comparison |
| Snapshot filtered by first `sent_at` | A past date can be rebuilt |
| `notify` writes a log line | Real alerting is Module 9 |

Limit: the stream has had little or no new data since early November, so recent
backfill dates are expected to give identical counts. Matching them shows the DAG
agrees with the scheduled query, not that the date filter handles changing data.

Verify with `compare_snapshots.sql`. Delete the Composer environment afterwards; it bills while it exists.
