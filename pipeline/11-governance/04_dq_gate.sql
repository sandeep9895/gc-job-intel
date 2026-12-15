-- Standalone data-quality gate: Module 1's checks as a scheduled query (BigQuery scheduled queries).
-- Reads jobs_curated.postings, writes one row per check to jobs_quality.dq_gate_results,
-- and FAILS the run if any check failed, so the failure alert fires.
-- Runs as the dq-validator service account: read access on jobs_curated, write access only on jobs_quality.
-- Only job_id, title, company_name and listed_at are read, never the policy-tagged description column.
DECLARE gate_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP();

CREATE TABLE IF NOT EXISTS `gc-job-intel.jobs_quality.dq_gate_results` (
  run_ts TIMESTAMP, check_name STRING, passed BOOL, observed FLOAT64, threshold STRING);

INSERT INTO `gc-job-intel.jobs_quality.dq_gate_results`
WITH m AS (
  SELECT COUNT(*) AS n,
         COUNTIF(job_id IS NULL) AS null_job_id,
         COUNTIF(listed_at IS NULL) AS null_listed_at,
         SAFE_DIVIDE(COUNTIF(title IS NULL), COUNT(*)) AS title_null_rate,
         SAFE_DIVIDE(COUNTIF(company_name IS NULL), COUNT(*)) AS company_null_rate
  FROM `gc-job-intel.jobs_curated.postings`
),
prev AS (
  -- row count at the latest run that passed the drop check (none on the first run)
  SELECT CAST(observed AS INT64) AS n
  FROM `gc-job-intel.jobs_quality.dq_gate_results`
  WHERE check_name = 'row_count_vs_previous' AND passed
  ORDER BY run_ts DESC LIMIT 1
)
SELECT gate_ts, 'row_count_nonzero', n > 0, n, '> 0' FROM m
UNION ALL SELECT gate_ts, 'null_job_id', null_job_id = 0, null_job_id, '= 0' FROM m
UNION ALL SELECT gate_ts, 'null_listed_at', null_listed_at = 0, null_listed_at, '= 0' FROM m
UNION ALL SELECT gate_ts, 'title_null_rate', IFNULL(title_null_rate, 1) <= 0.001, title_null_rate, '<= 0.001' FROM m
UNION ALL SELECT gate_ts, 'company_null_rate', IFNULL(company_null_rate, 1) <= 0.05, company_null_rate, '<= 0.05' FROM m
UNION ALL SELECT gate_ts, 'row_count_vs_previous', n >= 0.8 * IFNULL((SELECT n FROM prev), 0), n,
                 '>= 80% of the last passing run' FROM m;

ASSERT (
  SELECT COUNTIF(NOT passed) = 0
  FROM `gc-job-intel.jobs_quality.dq_gate_results`
  WHERE run_ts = gate_ts
) AS 'data quality gate failed: see jobs_quality.dq_gate_results';
