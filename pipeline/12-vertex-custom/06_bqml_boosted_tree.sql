-- Module 6, step 6: BigQuery ML boosted trees on the SAME fixed split.
-- Why: the Vertex job's tree model scored AUC 0.9498 against 0.9028/0.9095 for the logistic models. That gain
-- may come from the model type, not from Vertex. If BigQuery ML boosted trees reach a similar AUC, custom
-- training was not needed to get it.
-- Settings are similar to, not identical to, the scikit-learn HistGradientBoosting model in train.py
-- (BigQuery ML has different defaults, so the comparison is approximate). Settings are fixed before looking
-- at the result; they are not tuned on the holdout.
CREATE OR REPLACE MODEL `gc-job-intel.jobs_curated.ghost_model_bt_fixedsplit`
OPTIONS (
  model_type = 'BOOSTED_TREE_CLASSIFIER',
  input_label_cols = ['is_stale'],
  auto_class_weights = TRUE,
  data_split_method = 'NO_SPLIT',
  max_iterations = 100,
  learn_rate = 0.1,
  max_tree_depth = 6
) AS
SELECT * EXCEPT (job_id, company_name, is_holdout)
FROM `gc-job-intel.jobs_curated.ghost_training_split`
WHERE NOT is_holdout;

SELECT roc_auc, precision, recall
FROM ML.EVALUATE(
  MODEL `gc-job-intel.jobs_curated.ghost_model_bt_fixedsplit`,
  (SELECT * EXCEPT (job_id, company_name, is_holdout)
   FROM `gc-job-intel.jobs_curated.ghost_training_split`
   WHERE is_holdout));
