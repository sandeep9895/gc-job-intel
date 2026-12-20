-- Run only after the billing export table exists (Billing export to dataset billing_export, US multi-region).
-- The export table is named gcp_billing_export_v1_<BILLING_ACCOUNT_ID> with dashes in the ID replaced by underscores;
-- the setup step in README replaces the placeholder at run time, so the ID is not kept in this repo.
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
