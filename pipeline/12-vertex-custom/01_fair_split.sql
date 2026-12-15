-- Module 6, step 1: one fixed train/holdout split that BOTH models will use.
-- Why: the original BigQuery ML model (ghost_model_v1) picked its own random 20% to evaluate on,
-- so its AUC of 0.90 cannot be compared to a different model scored on different rows.
-- Here the split is decided by a hash of job_id, so it is the same every time and for every model.
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.ghost_training_split` AS
SELECT
  *,
  MOD(ABS(FARM_FINGERPRINT(CAST(job_id AS STRING))), 10) < 2 AS is_holdout   -- about 20% of rows
FROM `gc-job-intel.jobs_curated.ghost_training`;

-- Check: sizes and stale rate in each part. The two stale rates should be close.
SELECT
  is_holdout,
  COUNT(*) AS n,
  ROUND(AVG(CAST(is_stale AS INT64)), 4) AS stale_rate
FROM `gc-job-intel.jobs_curated.ghost_training_split`
GROUP BY is_holdout
ORDER BY is_holdout;
