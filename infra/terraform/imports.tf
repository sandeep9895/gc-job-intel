# Adopt resources that already exist, so `terraform plan` compares against reality instead of
# proposing to create them. Import blocks need Terraform 1.5 or newer. Once applied they do
# nothing and can be deleted.

import {
  to = google_bigquery_dataset.dataset["jobs_raw"]
  id = "projects/gc-job-intel/datasets/jobs_raw"
}

import {
  to = google_bigquery_dataset.dataset["jobs_curated"]
  id = "projects/gc-job-intel/datasets/jobs_curated"
}

import {
  to = google_bigquery_dataset.dataset["jobs_ops"]
  id = "projects/gc-job-intel/datasets/jobs_ops"
}

import {
  to = google_bigquery_dataset.dataset["jobs_quality"]
  id = "projects/gc-job-intel/datasets/jobs_quality"
}

import {
  to = google_bigquery_dataset.dataset["jobs_staging"]
  id = "projects/gc-job-intel/datasets/jobs_staging"
}

import {
  to = google_bigquery_dataset.dataset["billing_export"]
  id = "projects/gc-job-intel/datasets/billing_export"
}

import {
  to = google_storage_bucket.lake
  id = "gc-job-intel-lake"
}

import {
  to = google_pubsub_topic.new_postings
  id = "projects/gc-job-intel/topics/new-postings"
}

import {
  to = google_service_account.sa["ops-checker"]
  id = "projects/gc-job-intel/serviceAccounts/ops-checker@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["dq-validator"]
  id = "projects/gc-job-intel/serviceAccounts/dq-validator@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["beam-runner"]
  id = "projects/gc-job-intel/serviceAccounts/beam-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["composer-runner"]
  id = "projects/gc-job-intel/serviceAccounts/composer-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["datafusion-runner"]
  id = "projects/gc-job-intel/serviceAccounts/datafusion-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["bigtable-reader"]
  id = "projects/gc-job-intel/serviceAccounts/bigtable-reader@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["beam-runner-bq-job-user"]
  id = "gc-job-intel roles/bigquery.jobUser serviceAccount:beam-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["composer-runner-bq-job-user"]
  id = "gc-job-intel roles/bigquery.jobUser serviceAccount:composer-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["datafusion-runner-bq-job-user"]
  id = "gc-job-intel roles/bigquery.jobUser serviceAccount:datafusion-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["dq-validator-bq-job-user"]
  id = "gc-job-intel roles/bigquery.jobUser serviceAccount:dq-validator@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["ops-checker-bq-job-user"]
  id = "gc-job-intel roles/bigquery.jobUser serviceAccount:ops-checker@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["composer-runner-worker"]
  id = "gc-job-intel roles/composer.worker serviceAccount:composer-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["beam-runner-dataflow-worker"]
  id = "gc-job-intel roles/dataflow.worker serviceAccount:beam-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["datafusion-runner-runner"]
  id = "gc-job-intel roles/datafusion.runner serviceAccount:datafusion-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["datafusion-runner-dataproc"]
  id = "gc-job-intel roles/dataproc.worker serviceAccount:datafusion-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_service_account.sa["demo-runner"]
  id = "projects/gc-job-intel/serviceAccounts/demo-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_iam_member.member["demo-runner-vertex-user"]
  id = "gc-job-intel roles/aiplatform.user serviceAccount:demo-runner@gc-job-intel.iam.gserviceaccount.com"
}

import {
  to = google_project_service.demo["run.googleapis.com"]
  id = "gc-job-intel/run.googleapis.com"
}

import {
  to = google_project_service.demo["artifactregistry.googleapis.com"]
  id = "gc-job-intel/artifactregistry.googleapis.com"
}

import {
  to = google_project_service.demo["cloudbuild.googleapis.com"]
  id = "gc-job-intel/cloudbuild.googleapis.com"
}

import {
  to = google_artifact_registry_repository.demo
  id = "projects/gc-job-intel/locations/us-central1/repositories/gc-job-intel-demo"
}

import {
  to = google_artifact_registry_repository_iam_member.build_writes_images
  id = "projects/gc-job-intel/locations/us-central1/repositories/gc-job-intel-demo roles/artifactregistry.writer serviceAccount:${var.project_number}-compute@developer.gserviceaccount.com"
}

import {
  to = google_cloud_run_v2_service.demo
  id = "projects/gc-job-intel/locations/us-central1/services/gc-job-intel-demo"
}
