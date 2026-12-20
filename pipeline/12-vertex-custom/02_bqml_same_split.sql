-- Module 6, step 2: retrain the BigQuery ML model on the training part only, same options as
-- 08_train_ghost_model_v1.sql, then evaluate it on the fixed holdout.
-- ghost_model_v1 is left untouched. This one is a new model: ghost_model_v1_fixedsplit.
CREATE OR REPLACE MODEL `gc-job-intel.jobs_curated.ghost_model_v1_fixedsplit`
OPTIONS (
  model_type = 'LOGISTIC_REG',
  input_label_cols = ['is_stale'],
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT'          -- we did the split ourselves
) AS
SELECT * EXCEPT (job_id, company_name, is_holdout)
FROM `gc-job-intel.jobs_curated.ghost_training_split`
WHERE NOT is_holdout;

-- AUC on the holdout rows (rows the model never saw).
SELECT roc_auc, precision, recall
FROM ML.EVALUATE(
  MODEL `gc-job-intel.jobs_curated.ghost_model_v1_fixedsplit`,
  (SELECT * EXCEPT (job_id, company_name, is_holdout)
   FROM `gc-job-intel.jobs_curated.ghost_training_split`
   WHERE is_holdout));
