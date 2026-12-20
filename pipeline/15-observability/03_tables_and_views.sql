-- Module 9: one table of model metrics, and three views the dashboard reads.
CREATE TABLE IF NOT EXISTS `gc-job-intel.jobs_ops.model_metrics_history` (
  measured_at TIMESTAMP, model STRING, roc_auc FLOAT64, eval_rows INT64, source STRING);

CREATE OR REPLACE VIEW `gc-job-intel.jobs_ops.v_snapshot_rows` AS
SELECT snapshot_date, SUM(postings) AS postings_scored, COUNT(*) AS risk_tiers
FROM `gc-job-intel.jobs_curated.daily_risk_snapshot`
GROUP BY snapshot_date;

-- Every scheduled-query run in the last 14 days: did it succeed, how much did it read.
CREATE OR REPLACE VIEW `gc-job-intel.jobs_ops.v_scheduled_query_runs` AS
SELECT DATE(creation_time) AS run_date, creation_time,
       LEFT(REGEXP_REPLACE(query, r'\s+', ' '), 70) AS query_start,
       IF(error_result IS NULL, 'succeeded', CONCAT('failed: ', error_result.reason)) AS outcome,
       ROUND(total_bytes_billed / 1e6, 1) AS mb_billed
FROM `region-us-central1`.INFORMATION_SCHEMA.JOBS
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY)
  AND parent_job_id IS NULL AND state = 'DONE'
  AND EXISTS (SELECT 1 FROM UNNEST(labels) l WHERE l.key = 'data_source_id' AND l.value = 'scheduled_query');

CREATE OR REPLACE VIEW `gc-job-intel.jobs_ops.v_model_auc` AS
SELECT measured_at, model, roc_auc, eval_rows, source FROM `gc-job-intel.jobs_ops.model_metrics_history`;
