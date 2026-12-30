#!/usr/bin/env bash
# Creates the Cloud Storage bucket that will hold Terraform state. SAFE BY DEFAULT: without CONFIRM=yes it only prints
# what it would do. Run in Cloud Shell:   bash infra/terraform/create_state_bucket.sh
#   CONFIRM=yes   actually create the bucket
# The bucket is made with gcloud on purpose: Terraform cannot create the bucket that stores its own state.
# It is not imported into Terraform.
set -euo pipefail

PROJECT="${PROJECT:-gc-job-intel}"
LOCATION="${LOCATION:-us-central1}"
BUCKET="${BUCKET:-gc-job-intel-tfstate}"

cat <<EST
Plan:
  bucket   gs://${BUCKET}  (project ${PROJECT}, location ${LOCATION})
  settings uniform bucket-level access, public access prevention enforced, object versioning on

Expected cost (judgment, not measured): a state file is well under 1 MB and each version is a few KB, so storage stays far below the
free tier for a regional bucket; operations are a handful per Terraform run. Expect about zero dollars a month.
EST

CMDS=(
  "gcloud storage buckets create gs://${BUCKET} --project ${PROJECT} --location ${LOCATION} --uniform-bucket-level-access --public-access-prevention"
  "gcloud storage buckets update gs://${BUCKET} --project ${PROJECT} --versioning"
)

if [ "${CONFIRM:-no}" != "yes" ]; then
  echo; echo "DRY RUN. Commands that would run:"; printf '  %s\n' "${CMDS[@]}"
  echo; echo "Nothing was changed. Re-run with CONFIRM=yes to create the bucket."; exit 0
fi

for c in "${CMDS[@]}"; do echo "+ $c"; eval "$c"; done
echo
echo "Bucket created. Next: uncomment the backend \"gcs\" block in versions.tf, then run: terraform init -migrate-state"
