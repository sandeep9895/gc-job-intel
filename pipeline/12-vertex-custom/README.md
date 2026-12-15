# Module 6: custom training and Vertex AI endpoints

Status: **in progress (started 2026-12-15).** Custom training job done and measured; model not yet registered or deployed.

## Goal
Retrain the ghost-job classifier as a Vertex AI custom job on the same leak-free features, register it,
serve it from an endpoint, and compare it with the BigQuery ML model on AUC, latency, cost and effort.

## Fair comparison: one fixed holdout (done 2026-12-15)
`ghost_model_v1` was evaluated on a random 20% that BigQuery chose itself, so its AUC cannot be compared
with another model scored on other rows. `01_fair_split.sql` splits `ghost_training` by a hash of `job_id`.

| Part | Rows | Stale rate |
|---|---|---|
| Training | 99,172 | 0.018 |
| Holdout | 24,677 | 0.0178 |

About 440 holdout rows are stale, so differences of a point or two in AUC between models are within noise.

## BigQuery ML baseline on that holdout (done 2026-12-15)
`02_bqml_same_split.sql` retrains the same logistic regression (class weights on) on the training rows only
as `ghost_model_v1_fixedsplit` and scores the holdout rows:

| ROC AUC | Precision (threshold 0.5) | Recall (threshold 0.5) |
|---|---|---|
| 0.9028 | 0.188 | 0.704 |

BigQuery reported NULLs in `experience_level`, `description_length`, `company_other_postings` and
`company_stale_rate_loo` and imputes them automatically. The Vertex model must impute too, or the comparison
is unfair.

## Known caveat
`company_stale_rate_loo` is computed over all rows before the split, so a holdout row's company rate includes
other holdout rows' labels. It is the same for both models, so the comparison stays fair, but absolute AUC
may be slightly optimistic.

## Finding that changes the plan
Google's documentation says no newer prebuilt training images are planned for scikit-learn or XGBoost and
the existing ones have reached end of availability. Training will use a custom container instead. The
prebuilt scikit-learn 1.6 prediction image is still listed, so the model will be trained with a matching
scikit-learn version.

## Vertex custom training results (2026-12-15)
Same 99,172 training rows and 24,677 holdout rows as the BigQuery ML baseline. Threshold 0.5.

| Model | ROC AUC | Precision | Recall | Fit time |
|---|---|---|---|---|
| BigQuery ML logistic regression (`ghost_model_v1_fixedsplit`) | 0.9028 | 0.188 | 0.704 | not recorded |
| Vertex custom job, logistic regression (same settings) | 0.9095 | 0.180 | 0.722 | 3 s |
| Vertex custom job, gradient-boosted trees (extra) | 0.9498 | 0.240 | 0.795 | 2.1 s |

- The two logistic models differ by 0.007 AUC. With about 440 stale postings in the holdout that is within
  noise, so the honest reading is "the same model". Custom training did not make the logistic model better.
- The tree model is about 0.04 AUC higher. That gain comes from the model family, not from Vertex. BigQuery ML
  can also train boosted trees (`BOOSTED_TREE_CLASSIFIER`); that comparison has not been run yet, so this table
  does not show whether custom training is needed to get it.
- Only the logistic model is being registered and deployed, because it is the like-for-like comparison and
  that choice was made before seeing the results.

## Wall-clock time for the job (from the job log, UTC)
Submitted about 23:25. Provisioning messages ran until 23:36:28 and the job reported running at 23:39:31.
Training itself ran about 17 seconds (23:39:23 to 23:39:40). Teardown took from 23:40:01 to 23:43:23.
Total about 18 minutes, of which the code was about 17 seconds. Whether Vertex bills the provisioning and
teardown time is not yet confirmed; to be read from Billing.
