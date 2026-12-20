-- Record the AUC of both fixed-split models on the same 24,677-row holdout.
INSERT INTO `gc-job-intel.jobs_ops.model_metrics_history` (measured_at, model, roc_auc, eval_rows, source)
SELECT CURRENT_TIMESTAMP(), 'ghost_model_v1_fixedsplit', roc_auc,
       (SELECT COUNT(*) FROM `gc-job-intel.jobs_curated.ghost_training_split` WHERE is_holdout), 'scheduled_ml_evaluate'
FROM ML.EVALUATE(MODEL `gc-job-intel.jobs_curated.ghost_model_v1_fixedsplit`,
  (SELECT * EXCEPT (job_id, company_name, is_holdout) FROM `gc-job-intel.jobs_curated.ghost_training_split` WHERE is_holdout))
UNION ALL
SELECT CURRENT_TIMESTAMP(), 'ghost_model_bt_fixedsplit', roc_auc,
       (SELECT COUNT(*) FROM `gc-job-intel.jobs_curated.ghost_training_split` WHERE is_holdout), 'scheduled_ml_evaluate'
FROM ML.EVALUATE(MODEL `gc-job-intel.jobs_curated.ghost_model_bt_fixedsplit`,
  (SELECT * EXCEPT (job_id, company_name, is_holdout) FROM `gc-job-intel.jobs_curated.ghost_training_split` WHERE is_holdout));
