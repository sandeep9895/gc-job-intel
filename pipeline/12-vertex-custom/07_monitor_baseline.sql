-- Module 6, step 7: baseline table for Vertex Model Monitoring skew detection.
-- Training rows only (never the holdout), the 9 model features plus the label.
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.ghost_monitor_baseline` AS
SELECT
  description_length, company_other_postings, company_stale_rate_loo,
  experience_level, work_type, application_type, is_remote, has_salary, is_senior_title,
  is_stale
FROM `gc-job-intel.jobs_curated.ghost_training_split`
WHERE NOT is_holdout;
