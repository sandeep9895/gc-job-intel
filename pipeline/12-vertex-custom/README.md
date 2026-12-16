# Module 6: custom training and Vertex AI endpoints

Status: **in progress (started 2026-12-15).** Training, registry, endpoint deploy and scoring done and measured (2026-12-15); monitoring not yet done; endpoint undeployed (see below).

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

## Registry and endpoint (2026-12-15)
Model `ghost-logistic-v1` registered (custom container, artifacts `gs://gc-job-intel-vertex/ghost-v1/model`).
Endpoint `ghost-endpoint` created (free), then the model deployed on one `n1-standard-2` node
(min 1, max 1 replica, service account `vertex-trainer`). Deploy took about 22 minutes. Google lists this
node at $0.1095 an hour (us-central1, online prediction), billed from deployment until undeploy.

## Scoring 100 postings through the endpoint (2026-12-15)
`05_score_endpoint.py`: 100 holdout postings (50 stale, 50 not stale, fixed order), each sent as its own
request from Cloud Shell, compared with BigQuery ML `ghost_model_v1_fixedsplit` on the same rows.

| Measure | Vertex endpoint | BigQuery ML |
|---|---|---|
| ROC AUC on these 100 | 0.8744 | 0.8612 |
| Latency, single posting (median / p95 / max) | 295 ms / 322 ms / 986 ms | not measured |
| Latency, one request with all 100 | 344 ms | not measured |

- With 50 stale and 50 not stale postings, an AUC has a sampling error of roughly 0.04, so 0.874 vs 0.861 is
  not a difference. Both are a little under the 0.90 on the full holdout, which is normal for a small sample.
- The largest difference between the two models' probabilities on any posting was 0.109. They are separately
  trained models (different optimiser and imputation), so they are not expected to match exactly. This is not a
  check that the endpoint reproduces the training job's model; that check was not done.
- Latency was timed from Cloud Shell, whose location was not checked, so it includes network time. One request
  of 100 postings took only about 50 ms more than one posting, so most of the 295 ms is fixed overhead
  (network and request handling), not model compute.
- BigQuery ML has no always-on serving endpoint; its predictions come from a query, so there is no like-for-like
  per-request latency figure yet.

## Endpoint undeployed (2026-12-15, about 19:34 local)
`undeploy-model` run, then `describe` showed only `displayName: ghost-endpoint` and no `deployedModels`
section, so no node is running. The node was deployed from about 19:00 to 19:34 (about 34 minutes; about 6 cents
at the listed $0.1095 an hour, not yet checked against Billing). The empty endpoint, the registered model, the
`gc-ml` image and the bucket still exist for a later redeploy; they are deleted at the end of the module.

## Not done yet
- Model monitoring with a skew alert. Google's documentation says the check interval can be set to no less than
  1 hour, and the older service expects tabular AutoML or imported custom models and an analysis schema, so
  whether this endpoint is compatible has not been tested. To be researched and done as its own sitting.
- Check that the endpoint reproduces the training job's logistic model on the same inputs.
- Cost and operational-effort columns of the side-by-side table; Billing for the training job, build and node.

## BigQuery ML boosted trees on the same split (2026-12-15)
`06_bqml_boosted_tree.sql`: `BOOSTED_TREE_CLASSIFIER`, 100 iterations, learn rate 0.1, depth 6, class weights on,
trained on the training rows, scored on the 24,677 holdout rows. Settings were fixed before seeing the result.

| Model (same fixed split) | ROC AUC | Precision @0.5 | Recall @0.5 |
|---|---|---|---|
| BigQuery ML logistic | 0.9028 | 0.188 | 0.704 |
| Vertex custom, logistic | 0.9095 | 0.180 | 0.722 |
| BigQuery ML boosted trees | 0.9426 | 0.168 | 0.802 |
| Vertex custom, boosted trees | 0.9498 | 0.240 | 0.795 |

- Reading: the AUC gain over logistic regression comes from using trees, not from Vertex. BigQuery ML trees are
  0.007 AUC below the Vertex trees, within noise with about 440 stale postings in the holdout. Custom training was
  not needed to get the better accuracy on this data.
- Precision and recall at a fixed 0.5 cut-off depend on how class weighting shifts probabilities and are not a
  fair basis for comparing the rows; AUC is the comparison. Tree settings are similar, not identical, across the
  two platforms.
- Wall-clock time: the BigQuery ML tree job took 1,067 s (about 18 min) and the BigQuery ML logistic job 34 s.
  The Vertex job took about 18 min in total, of which the model fits were 3 s and 2.1 s. These are not like for
  like: the Vertex figure is dominated by starting and stopping the machine.
- BigQuery warned that the four columns with NULLs are imputed automatically; the same applies to this model.
