#!/bin/bash
# Module 6, step 3: one-time setup for custom training (run in Cloud Shell, project gc-job-intel).
# Record of what was run; each command is safe to read, but do not re-run blindly.
set -e
PROJECT=gc-job-intel
REGION=us-central1
SA=vertex-trainer@${PROJECT}.iam.gserviceaccount.com

gcloud config set project $PROJECT
gcloud services enable cloudbuild.googleapis.com                       # builds the container image

# Image repository (images cost pennies a month; deleted at the end of the module)
gcloud artifacts repositories create gc-ml --repository-format=docker --location=$REGION \
  --description="gc-job-intel Module 6 images"

# Bucket for model files
gcloud storage buckets create gs://${PROJECT}-vertex --location=$REGION --uniform-bucket-level-access

# A dedicated service account for the training job and the endpoint (least privilege, as in Module 5)
gcloud iam service-accounts create vertex-trainer --display-name="Vertex training and serving (Module 6)"
gcloud storage buckets add-iam-policy-binding gs://${PROJECT}-vertex \
  --member=serviceAccount:$SA --role=roles/storage.objectAdmin
gcloud projects add-iam-policy-binding $PROJECT \
  --member=serviceAccount:$SA --role=roles/bigquery.jobUser --condition=None
# Read access to one dataset only, not the whole project
bq query --use_legacy_sql=false --location=$REGION \
  "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA \`${PROJECT}.jobs_curated\` TO 'serviceAccount:${SA}'"
