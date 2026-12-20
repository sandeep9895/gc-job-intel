-- Fail the scheduled run if today's (UTC) nightly snapshot is missing. The snapshot runs at 05:00 UTC; this runs at 06:00 UTC.
ASSERT EXISTS (
  SELECT 1 FROM `gc-job-intel.jobs_curated.daily_risk_snapshot` WHERE snapshot_date = CURRENT_DATE('UTC')
) AS 'Freshness check failed: no nightly snapshot for today (UTC)';
