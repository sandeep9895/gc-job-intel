-- Compare the Composer snapshot with the scheduled-query snapshot, day by day.
-- Only dates present in the Composer table are checked. Every row should say MATCH.
WITH dates AS (
  SELECT DISTINCT snapshot_date FROM `gc-job-intel.jobs_curated.daily_risk_snapshot_composer`
)
SELECT
  snapshot_date,
  risk_tier,
  o.postings AS scheduled_query,
  c.postings AS composer,
  IF(o.postings = c.postings, 'MATCH', 'DIFFERENT') AS result
FROM (
  SELECT * FROM `gc-job-intel.jobs_curated.daily_risk_snapshot`
  WHERE snapshot_date IN (SELECT snapshot_date FROM dates)
) AS o
FULL OUTER JOIN `gc-job-intel.jobs_curated.daily_risk_snapshot_composer` AS c
  USING (snapshot_date, risk_tier)
ORDER BY snapshot_date, risk_tier;
