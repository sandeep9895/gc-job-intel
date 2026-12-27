# Module 9: monitoring, alerting and cost

Status: **built and verified 2026-12-20; cost measured for 2026-12-19 to 2026-12-21.** Dashboard and alerts are live and both failure tests passed. A full monthly cost report waits for a month of billing export data. Only items marked "measured" have been run.

## Starting state (checked 2026-12-20)
- The nightly snapshot (`daily_risk_snapshot`, 05:00 UTC) has one row set for every day from 2026-11-04 to 2026-12-20 (47 days),
  101 postings scored per day in the days checked. The table it reads is small and static, so "rows processed" is flat by design.
  (An early note in this module said 8 snapshots; that came from a query limited to 8 rows and was wrong.)
- Two scheduled queries existed and their last runs succeeded: `daily_risk_snapshot` and the data-quality gate.
- A Cloud Monitoring log alert (scheduled-query failures to email) exists from Module 5.

## What was built (measured 2026-12-20)
| Piece | What it is | Evidence |
|---|---|---|
| Ops dataset `jobs_ops` (us-central1) | one history table and three views | `01_setup.sh` ran clean |
| Service account `ops-checker` | least privilege: read `jobs_curated`, write `jobs_ops`, run jobs | grants in `01_setup.sh` and `02_grants.sql` |
| Freshness check, daily 06:00 UTC | scheduled query with an `ASSERT` that today's snapshot exists | first run: SUCCEEDED |
| Model AUC check, Mondays 06:30 UTC | records AUC of both models, then `ASSERT` that both are at least 0.85 | first run: SUCCEEDED; AUC 0.9426 (boosted trees) and 0.9028 (logistic), 24,677 holdout rows |
| Billing export (standard usage cost) | Cloud Billing to BigQuery dataset `billing_export`, US multi-region | enabled; table exists; 8 rows covering 2026-10-01 to 2026-11-01 when checked (whole billing account); December not backfilled yet |
| Cost view `billing_export.v_daily_cost_by_service` | daily cost per service for this project only, gross, credits and net | created; returns 2 rows so far (BigQuery and Cloud Logging, 2026-11-01, both $0.00) |
| Dashboard (Looker Studio, "gc-job-intel operations") | run status table, snapshot rows over time, model AUC over time, daily cost by service | 4 of 4 panels live, checked in View mode 2026-12-20; the cost panel shows only the 2026-11-01 point until the backfill reaches December |

The checks fail the scheduled run on purpose (`ASSERT`), so the existing log alert fires. No new alert condition was added, so
there is no new alerting cost.

## Failure test 1: missing nightly snapshot (measured 2026-12-20)
A throwaway copy of the freshness check asked for tomorrow's snapshot, which cannot exist. Created 08:21 local time.
- The run failed within seconds: outcome `failed: invalidQuery` (how BigQuery reports a failed `ASSERT`), 13:21:47 UTC.
- An ERROR log appeared at 13:22:48 UTC.
- The Monitoring alert opened at 08:23:56 local time (about two minutes after the failure), and the email was in the inbox by 08:31 (not there at 08:25, so it took between 4 and 10 minutes).
- The email names the throwaway's scheduled query as the source.

## Failure test 2: AUC below threshold (measured 2026-12-20)
A throwaway copy of the AUC check with the threshold raised to 0.99, so both models (0.90 and 0.94) count as below it. It did not
write to the history table. Created 09:27 local time, about an hour after test 1.
- The run failed: outcome `failed: invalidQuery`, 14:27:19 UTC. An ERROR log followed at 14:28:20 UTC.
- The Alerting page still showed one alert, the one from test 1, because the policy has a single alert condition and that alert
  was still open. A second email arrived by 09:32 for the new failure (it names the AUC throwaway's scheduled query), attached to
  the same open alert.
- So a failing check re-notifies, but the dashboard of alerts shows one open alert, not one per failure.

## Clean-up (measured 2026-12-20)
Both throwaway scheduled queries were deleted with `08_cleanup_tests.sh`. Four scheduled queries remain, all SUCCEEDED: the nightly
snapshot, the data-quality gate, and the two real ops checks.

## Cost
Measured: $0.04 total for the whole project over 2026-12-19 to 2026-12-21 (Cloud Billing report; usage $0.07 less $0.03 shown as savings), against this module's $0.50 cap. Almost all of it is the earlier Module 7 and 8 evaluation work. The checks, dashboard and billing export are left running by agreement. See `COST_REPORT.md`; it covers three days, not a month.

## Honest limits
- The nightly snapshot reads a static table, so "rows processed" is flat; the panel is for spotting a missed day or a drop.
- AUC history has one measurement per model so far; it only becomes a trend as the Monday check accumulates points or models are retrained.
- In this test the email took under 10 minutes from failure to inbox. It is a notification, not a page.
- A new Looker Studio data source typed a count column as a date and had to be corrected by hand; worth checking on any new view.
- The cost panel is nearly empty today: the billing export has not backfilled past 2026-11-01, so it cannot show the Module 7 and 8 days yet.
- The export table covers the whole billing account; the view filters to this project.
- The dashboard runs on the owner's Google credentials.

## Files
`01_setup.sh`, `02_grants.sql`, `03_tables_and_views.sql`, `04a_record_auc.sql`, `04b_auc_check.sql`, `05_freshness_check.sql`,
`06_schedule.sh`, `07_failure_test.sh`, `08_cleanup_tests.sh`, `09_cost_view.sql`, `COST_REPORT.md`.
