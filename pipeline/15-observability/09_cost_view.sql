-- Run only after the billing export table exists (Billing export to dataset billing_export, US multi-region).
-- The export table is named gcp_billing_export_v1_<BILLING_ACCOUNT_ID> with dashes in the ID replaced by underscores;
-- The ID is not kept in this repo. On 2026-12-20 the view was created by a one-line shell command that looked the table name up at
-- run time (bq ls billing_export | grep -o 'gcp_billing_export_v1_[A-Za-z0-9_]*'); this file shows the same definition with a placeholder.
-- Daily cost per service for this project, net of credits (credits are negative amounts).
CREATE OR REPLACE VIEW `gc-job-intel.billing_export.v_daily_cost_by_service` AS
SELECT
  DATE(usage_start_time) AS usage_date,
  service.description AS service,
  ROUND(SUM(cost), 4) AS gross_cost,
  ROUND(SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 4) AS credits,
  ROUND(SUM(cost) + SUM(IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 4) AS net_cost
FROM `gc-job-intel.billing_export.gcp_billing_export_v1_<BILLING_ACCOUNT_ID>`
WHERE project.id = 'gc-job-intel'
GROUP BY usage_date, service;
