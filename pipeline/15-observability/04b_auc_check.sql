-- Fail the scheduled run (and so trigger the existing alert) if the latest AUC of either model is below 0.85.
ASSERT (
  SELECT MIN(roc_auc) FROM (
    SELECT ARRAY_AGG(roc_auc ORDER BY measured_at DESC LIMIT 1)[OFFSET(0)] AS roc_auc
    FROM `gc-job-intel.jobs_ops.model_metrics_history` GROUP BY model)
) >= 0.85 AS 'AUC check failed: latest AUC is below 0.85';
