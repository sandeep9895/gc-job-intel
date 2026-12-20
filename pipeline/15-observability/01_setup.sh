#!/usr/bin/env bash
# Module 9 step 1 (Cloud Shell): ops dataset, a least-privilege service account for the checks, tables and views.
# No project number or email is typed here: the number is read from gcloud at run time.
set -e
P=gc-job-intel
PN=$(gcloud projects describe $P --format='value(projectNumber)')
SA=ops-checker@$P.iam.gserviceaccount.com

bq --location=us-central1 mk --dataset --description "Ops: scheduled checks, run status, model metrics" $P:jobs_ops
gcloud iam service-accounts create ops-checker --display-name "gc-job-intel ops checker" --project $P
sleep 15   # let the new account propagate
gcloud projects add-iam-policy-binding $P --member "serviceAccount:$SA" --role roles/bigquery.jobUser --condition=None --quiet >/dev/null
# BigQuery's scheduling service must be allowed to run queries as this one account.
gcloud iam service-accounts add-iam-policy-binding $SA \
  --member "serviceAccount:service-$PN@gcp-sa-bigquerydatatransfer.iam.gserviceaccount.com" \
  --role roles/iam.serviceAccountTokenCreator --quiet >/dev/null

bq query --nouse_legacy_sql --location=us-central1 < 02_grants.sql
bq query --nouse_legacy_sql --location=us-central1 < 03_tables_and_views.sql
echo "done: dataset, service account, grants, tables and views"
