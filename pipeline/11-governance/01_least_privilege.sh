#!/usr/bin/env bash
# Record of the commands run on 2026-12-14 for Module 5, Session A (least privilege).
# Read it as a log, not a script to re-run: some steps remove access.
# Placeholders: <PROJECT_NUMBER> = numeric project number, <OWNER> = project owner's Google account.

P=gc-job-intel

# 1. Create one service account per stage (additive)
for sa in beam-runner datafusion-runner dq-validator bigtable-reader; do
  gcloud iam service-accounts create $sa --display-name="gc-job-intel $sa"
done

# 2. Narrow grants (additive)
B=serviceAccount:beam-runner@$P.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $P --member=$B --role=roles/dataflow.worker --condition=None
gcloud projects add-iam-policy-binding $P --member=$B --role=roles/bigquery.jobUser --condition=None
gcloud storage buckets add-iam-policy-binding gs://dataflow-staging-us-central1-<PROJECT_NUMBER> --member=$B --role=roles/storage.objectAdmin
bq query --use_legacy_sql=false "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$P.jobs_raw\` TO \"$B\""

F=serviceAccount:datafusion-runner@$P.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $P --member=$F --role=roles/datafusion.runner --condition=None
gcloud projects add-iam-policy-binding $P --member=$F --role=roles/dataproc.worker --condition=None
gcloud projects add-iam-policy-binding $P --member=$F --role=roles/bigquery.jobUser --condition=None
bq query --use_legacy_sql=false "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$P.jobs_staging\` TO \"$F\""

D=serviceAccount:dq-validator@$P.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $P --member=$D --role=roles/bigquery.jobUser --condition=None
for ds in jobs_raw jobs_curated jobs_staging; do
  bq query --use_legacy_sql=false "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA \`$P.$ds\` TO \"$D\""
done

# 3. composer-runner: dataset-level access first, then remove the project-wide grant
C=serviceAccount:composer-runner@$P.iam.gserviceaccount.com
for ds in jobs_curated jobs_raw; do
  bq query --use_legacy_sql=false "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA \`$P.$ds\` TO \"$C\""
done
gcloud projects remove-iam-policy-binding $P --member=$C --role=roles/bigquery.dataEditor --condition=None

# 4. Data Fusion's service agent must be allowed to act as datafusion-runner
DF_AGENT=serviceAccount:service-<PROJECT_NUMBER>@gcp-sa-datafusion.iam.gserviceaccount.com
gcloud iam service-accounts add-iam-policy-binding datafusion-runner@$P.iam.gserviceaccount.com --member=$DF_AGENT --role=roles/iam.serviceAccountUser

# 5. Take editor away from the default Compute Engine account (rollback: add-iam-policy-binding)
CS=serviceAccount:<PROJECT_NUMBER>-compute@developer.gserviceaccount.com
gcloud projects remove-iam-policy-binding $P --member=$CS --role=roles/editor --condition=None
bq query --use_legacy_sql=false "REVOKE \`roles/bigquery.dataOwner\` ON SCHEMA \`$P.jobs_staging\` FROM \"$CS\""

# 6. Tests: temporary Token Creator for the owner, then act as each account.
#    Always check the token is non-empty; an empty token makes bq fall back to the owner's login.
#    gcloud iam service-accounts add-iam-policy-binding <SA> --member=user:<OWNER> --role=roles/iam.serviceAccountTokenCreator
#    TOKEN=$(gcloud auth print-access-token --impersonate-service-account=<SA>)
#    [ -n "$TOKEN" ] && bq --oauth_access_token=$TOKEN query --use_legacy_sql=false "<statement>"
#    Results are in README.md (T1-T11).

# 7. Remove the temporary Token Creator grants on all four accounts
#    gcloud iam service-accounts remove-iam-policy-binding <SA> --member=user:<OWNER> --role=roles/iam.serviceAccountTokenCreator
