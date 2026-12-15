# Module 6: custom training and Vertex AI endpoints

Status: **in progress (started 2026-12-15).** Nothing on Vertex has been created yet.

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
