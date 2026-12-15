#!/usr/bin/env bash
# Record of the commands run in Cloud Shell on 2026-12-15 to schedule the data-quality gate
# (04_dq_gate.sql) and to prove its alert. Not meant to be re-run blindly.
# <PROJECT_NUMBER> is the numeric project number; <OWNER> is the project owner's Google account.
P=gc-job-intel
PN=<PROJECT_NUMBER>

# 1. Results dataset, and the only write access the validator gets.
bq --location=us-central1 mk --dataset --description "Data-quality gate results" $P:jobs_quality
bq query --use_legacy_sql=false "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$P.jobs_quality\` TO \"serviceAccount:dq-validator@$P.iam.gserviceaccount.com\""
# BigQuery's scheduling service must be able to run queries as dq-validator (on that one account only).
gcloud iam service-accounts add-iam-policy-binding dq-validator@$P.iam.gserviceaccount.com \
  --member=serviceAccount:service-$PN@gcp-sa-bigquerydatatransfer.iam.gserviceaccount.com \
  --role=roles/iam.serviceAccountTokenCreator

# 2. First attempt FAILED: it passed --target_dataset=jobs_quality. The run was rejected with
#    "Dataset specified in the query ('') is not consistent with Destination dataset" because a
#    multi-statement script that names its tables in full takes no destination dataset.
#    Deleted and recreated WITHOUT --target_dataset:
cp 04_dq_gate.sql /tmp/dq_gate.sql
bq mk --transfer_config --location=us-central1 --project_id=$P \
  --display_name="gc-job-intel data quality gate" --data_source=scheduled_query \
  --schedule="every 24 hours" --service_account_name=dq-validator@$P.iam.gserviceaccount.com \
  --params="$(python3 -c 'import json; print(json.dumps({"query": open("/tmp/dq_gate.sql").read()}))')"
# A new scheduled query also runs once straight away, and one more run was started by hand:
#   bq mk --transfer_run --run_time=<now, UTC> <config name>

# 3. Failure-email setting (set in the console, read back through the API):
#   curl -s -H "Authorization: Bearer $(gcloud auth print-access-token)" \
#     "https://bigquerydatatransfer.googleapis.com/v1/<config name>" | grep -A2 emailPreferences
#   -> enableFailureEmail: true. No such email arrived in testing (see README).

# 4. Alert test. A throwaway copy of four columns with about 1% of job_id blanked (1,177 of 123,849):
bq query --use_legacy_sql=false "CREATE OR REPLACE TABLE \`$P.jobs_quality._dq_test_postings\` AS SELECT IF(MOD(ABS(FARM_FINGERPRINT(CAST(job_id AS STRING))),100)=0, NULL, job_id) AS job_id, title, company_name, listed_at FROM \`$P.jobs_curated.postings\`"
# A test copy of the gate (table names swapped), scheduled the same way as dq-validator:
sed -e 's/jobs_curated\.postings/jobs_quality._dq_test_postings/' -e 's/dq_gate_results/dq_gate_results_test/g' 04_dq_gate.sql > /tmp/dq_gate_test.sql
#   bq mk --transfer_config ... --display_name="dq gate TEST delete me" ... (same flags as step 2)
# A first test schedule made in the console landed in location US (the dataset is us-central1) and
# failed for that reason before reaching the check; it was deleted and remade from the command line.

# 5. The alert itself was made in the console: Logs Explorer -> Create log alert.
#    Filter:        resource.type="bigquery_dts_config"  severity>=ERROR
#    Severity:      Error;  channel: one email notification channel to <OWNER>
#    Timing:        5 min between notifications and 30 min autoclose for the test, then reset to 1 hour and 1 day
#                   (read back: curl .../v3/projects/gc-job-intel/alertPolicies -> period 3600s, autoClose 86400s).

# 6. Cleanup after the test (all confirmed gone by listing afterwards):
#   bq rm -f --transfer_config <test config>            (both the us-central1 one and the leftover US one)
#   bq rm -f -t $P:jobs_quality._dq_test_postings
#   bq rm -f -t $P:jobs_quality.dq_gate_results_test
