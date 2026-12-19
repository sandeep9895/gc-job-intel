# Module 6: custom training and Vertex AI endpoints

Status: **closed 2026-12-19 (started 2026-12-15).** Training, registry, endpoint deploy, scoring, the monitoring attempts, a BigQuery skew check and the Billing check are done and measured. Vertex's own skew alert was **not observed**. All Module 6 cloud resources deleted (see Cleanup). Vertex's own skew alert remains unverified.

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
Total about 18 minutes, of which the code was about 17 seconds. Billing (2026-12-19) shows 0.03 core-hours of
training usage at $0.00, so the 18 minutes of wall clock were not billed as machine time.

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

## Endpoint reproduces the saved model (2026-12-17)
`09_check_endpoint_matches_model.py` scores 200 holdout postings offline with the training job's `model.joblib`,
sends the same 200 to the endpoint in one request, and compares. Result: all 200 returned, largest difference
4.4e-16, mean 3.3e-17 (`RESULT: MATCH`). 62 of the 200 postings had at least one missing value, so the null
handling matches too. The script carries its own copy of `prepare()` from `trainer/features.py`, so it checks the
deployed container against the saved model, and checks the container's feature code only as far as the two copies agree.

## BigQuery ML scoring time (2026-12-17)
Scoring the same 100 holdout postings with `ML.PREDICT` on `ghost_model_v1_fixedsplit` took 3.26 s, 2.49 s and
2.45 s in three runs from Cloud Shell. This is a batch query and the figure is mostly BigQuery's fixed per-query
overhead. It is not comparable to the endpoint's per-posting latency (median 295 ms, batch of 100 in 344 ms),
because BigQuery ML has no always-on endpoint.

## Model monitoring set-up (2026-12-17, skew alert not observed)
Vertex Model Monitoring v1 on the endpoint, hourly, every request logged, 0.3 skew threshold on all 9 features,
`ghost_monitor_baseline` (the 99,172 training rows) as the baseline, alert by email and to Cloud Logging.
What went wrong on the way, kept because the next person will hit the same things:
- The first job was created without `--feature-thresholds`. `describe` showed only an empty drift config and no
  skew config, so it could never have raised a skew alert. It was deleted and recreated with all nine features listed.
  Check `describe` for `trainingPredictionSkewDetectionConfig` after creating a job; "submitted successfully" does not show it.
- The endpoint's own logging setting reads `null`; the job logs to its own BigQuery table
  (`model_deployment_monitoring_<endpoint id>.serving_predict`).
- The first batch of 1,100 requests logged only 143 rows (cause not found); a second batch of 1,100 logged about
  1,096. Of 3,000 skewed requests, 2 failed with a 502 (0.07%).
- The job stays `JOB_STATE_PENDING` with `scheduleState: OFFLINE` until its first scheduled run.
What the job did produce, by 02:24 local: statistics for all 9 features computed from the baseline table (so the
older Model Monitoring service did accept this custom-container endpoint and its feature schema), and state
`JOB_STATE_RUNNING`. No serving-side comparison or skew anomaly had been written by 02:29, when the job was paused
and the endpoint undeployed so the node would stop billing overnight. Logged traffic at that point: about 1,240
normal rows and about 3,000 skewed requests at 01:58, plus about 2,525 more skewed requests at 02:26-02:28 (the
other 475 of that batch failed with a 401 because `08_send_traffic.py` fetches one access token at the start and
it went stale mid-run; the script now asks for a new token every 10 minutes and retries once on a 401). Whether a skew alert fires is therefore still untested.

## Model monitoring retry (2026-12-17, 03:28 to 05:31 local): alert not observed
Because the first attempt ended before any serving analysis, the model was redeployed (about 03:28 to 03:47) and a new
job (`ghost-skew-monitor-v3`) was created with all nine thresholds at 0.3, the same baseline table and `is_stale`
as the target. `describe` confirmed the skew config, the baseline and the new deployed-model ID. Traffic sent:
1,100 normal requests (all ok), then two batches of 3,000 skewed requests (all ok, no errors; the token fix worked).
The request log table held 4,100 rows after the first skewed batch, exactly 1,100 + 3,000, so logging worked this time.
What happened next: the baseline statistics half was produced (11 per-feature entries in the job's output folder), the
job stayed `JOB_STATE_RUNNING`, but through 05:30 the output folder never showed any serving-side or skew output, no
`latestMonitoringPipelineMetadata` appeared, `nextScheduleTime` stayed at 09:00Z (04:00 local) while two hourly
boundaries passed, and no alert email arrived. A Cloud Logging read for the job's resource type returned nothing
(the filter may not have matched; this is not evidence either way). The job was paused and the model undeployed at
05:30. Node time about 2 h 3 min, roughly $0.23 at list price, not yet checked against Billing.
Conclusion, kept narrow: monitoring was configured correctly and its baseline half ran, but I did **not** see a
skew alert fire, so alerting is **not** verified on this endpoint. I do not know why the live-traffic analysis never
ran (schedule not advancing, analysis latency longer than two hours, or a limitation of monitoring a custom-container
endpoint are all possible; none was tested). If an alert is needed in production, test it first on a Vertex-built
(non-custom-container) model, or compute drift myself from the request log table with a scheduled BigQuery query.

## Skew check computed from the request log (2026-12-19)
`10_skew_check_from_log.sql` is my own substitute for the Vertex alert that never fired. It reads the 14,061 postings
the monitoring job logged in `serving_predict`, splits them into traffic batches (a gap over 120 s starts a new
batch, batches under 500 postings left out), and compares each batch with `ghost_monitor_baseline` (the 99,172
training rows): largest category-share difference for categorical and boolean features, Jensen-Shannon divergence
(log base 2) over the baseline's 10 quantile bins for numeric ones, against the same 0.3 threshold. One read-only query,
well under a cent. Times below are local (Dec 17):

| Batch | Postings | desc_len | other_post | stale_rate | exp_level | work_type | app_type | remote | salary | senior | Over 0.3 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 01:56 (normal and skewed merged) | 4,093 | 0.31 | 0.17 | 0.37 | 0.02 | 0.73 | 0.02 | 0.65 | 0.02 | 0.00 | 4 features |
| 02:25 skewed | 2,525 | 0.60 | 0.42 | 0.78 | 0.02 | 1.00 | 0.01 | 0.88 | 0.02 | 0.01 | 5 features |
| 03:48 **normal** | 1,100 | 0.00 | 0.00 | 0.00 | 0.03 | 0.03 | 0.03 | 0.02 | 0.03 | 0.00 | none |
| 03:53 skewed | 3,000 | 0.59 | 0.42 | 0.78 | 0.01 | 1.00 | 0.01 | 0.88 | 0.02 | 0.01 | 5 features |
| 04:31 skewed | 3,000 | 0.59 | 0.42 | 0.78 | 0.01 | 1.00 | 0.01 | 0.88 | 0.02 | 0.01 | 5 features |

Reading: the normal batch stays at 0.03 or below on every feature (no false alarm). Each skewed batch crosses 0.3 on
exactly the five features `08_send_traffic.py` distorts and stays at 0.02 or below on the four it leaves alone. The
01:56 row is diluted because about 1,100 normal and 3,000 skewed postings were sent within two minutes of each other
and landed in one batch; its `company_other_postings` stays at 0.17 for that reason. The 03:53 and 04:31 rows are
identical because the same random seed resampled the same 3,000 postings.
What this shows and does not show: the skew is detectable from the logged traffic and this check raises it with no
false alarm on normal traffic. It does **not** show that Vertex Model Monitoring's own alert works (still not
observed) and it is not Vertex's algorithm. It is also a manual query, not a scheduled alert.

## What it cost (Billing, 2026-12-19)
Billing Reports, 15 to 19 December, project `gc-job-intel`, grouped by SKU. Total **$0.48**, all of it Vertex AI;
BigQuery and Cloud Storage $0.00 (BigQuery ML training and scoring, the skew check and the monitoring log writes all
stayed inside the free allowance; the log writes were 13.59 MiB of streaming inserts). No Artifact Registry, Cloud Build
or Compute lines appeared.

| Item | Usage | Cost |
|---|---|---|
| Online prediction, CPU (endpoint node) | 5.32 core-hours | $0.19 |
| Online prediction, memory (endpoint node) | 19.94 GiB-hours | $0.10 |
| ML Monitoring, model analysis data volume | 0.05 GiB | $0.19 |
| Custom training (the job) | 0.03 core-hours | $0.00 |
| **Total** | | **$0.48** |

- The node is 2 cores and 7.5 GiB, so both prediction lines equal **2.66 billed node-hours**: $0.29, about $0.109 an
  hour, matching the $0.1095 list price. I had counted about 3.65 node-hours of wall clock over the three deploys;
  the bill shows 2.66 and I do not know why the difference. A node left up all month would cost about $79 (730 h at list price).
- Model Monitoring cost $0.19, as much as the node CPU, and produced no live result. My earlier estimate
  (about $0.02 for the 6.4 MB baseline) was about ten times too low. Likely cause: three jobs were created
  (two deleted) and each analyzed the baseline; that was not checked.
- Billing lags and its day boundaries do not match local time, so the per-day bars were not used.

## Side-by-side: BigQuery ML vs Vertex custom (same 24,677-row holdout, about 440 stale)
| | BigQuery ML | Vertex custom job + endpoint |
|---|---|---|
| AUC, logistic regression | 0.9028 | 0.9095 |
| AUC, boosted / gradient-boosted trees | 0.9426 | 0.9498 |
| Scoring latency | batch `ML.PREDICT`, 100 postings: 2.45 to 3.26 s (mostly per-query overhead; no always-on endpoint exists) | one posting per request: median 295 ms, p95 322 ms; 100 in one request: 344 ms (logistic model; the trees were not deployed) |
| Cost measured | $0.00 (inside the free allowance) | $0.48 total: nodes $0.29 for 2.66 h, monitoring $0.19, training $0.00 |
| Cost if left running | nothing to leave running | about $0.109 an hour, about $79 a month for one always-on node |
| Operational effort | one SQL statement per model (`02`, `06`); no images, accounts or nodes | container (5 trainer files), Artifact Registry repo and an IAM fix for the build, service account, job config, model registry, endpoint, 20 to 22 min per deploy, and a monitoring service that took three set-ups and never produced a live result |

Differences of about 0.01 AUC are noise at this holdout size. The 0.04 gain from trees over logistic regression is
real on this data and comes from the model family; both platforms reached it.

**Which to use, with the numbers.** For scoring postings in batch (a daily table of ghost-job scores) BigQuery ML:
equal accuracy class, $0.00 against about $79 a month for an always-on node, one SQL statement against a container
and endpoint. A custom endpoint is only worth it if something needs a score in a few hundred milliseconds for one
posting at a time (for example, scoring a posting at the moment it is submitted), or needs model code BigQuery ML
does not offer. For monitoring, the BigQuery skew check above is free and I have seen it work; Vertex's own monitor
cost $0.19 here and I never saw it alert.

## Cleanup (2026-12-19)
Deleted and checked with list commands afterwards: monitoring job, endpoint, registered model `ghost-logistic-v1`,
Artifact Registry repo `gc-ml` (with its images), buckets `gc-job-intel-vertex` (model files) and the Cloud Build staging
bucket, service account `vertex-trainer`, and the monitoring request-log dataset. Kept: the BigQuery ML models and the
`ghost_training_split` and `ghost_monitor_baseline` tables (free to store), and a small Google-created monitoring bucket.
Because the model bucket and the log dataset are gone, `05_score_endpoint.py`, `09_check_endpoint_matches_model.py` and
`10_skew_check_from_log.sql` cannot be rerun without retraining and redeploying; their results are recorded above.

## Not done
- Vertex's own skew alert was never observed (two attempts, see above). Only the BigQuery check was verified.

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
