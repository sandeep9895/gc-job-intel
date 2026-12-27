# Datasets only. Tables, views, routines and scheduled queries are created by the SQL
# and scripts in each pipeline module and are not managed here.
locals {
  datasets = {
    jobs_raw = {
      location    = "us-central1"
      description = "Raw job postings, loaded as-is"
    }
    jobs_curated = {
      location    = "us-central1"
      description = "Cleaned and modeled job data"
    }
    jobs_ops = {
      location    = "us-central1"
      description = "Ops: scheduled checks, run status, model metrics"
    }
    jobs_quality = {
      location    = "us-central1"
      description = "Data-quality gate results"
    }
    jobs_staging = {
      location    = "us-central1"
      description = null
    }
    billing_export = {
      location    = "US"
      description = "Cloud Billing export"
    }
  }
}

resource "google_bigquery_dataset" "dataset" {
  for_each = local.datasets

  project     = var.project_id
  dataset_id  = each.key
  location    = each.value.location
  description = each.value.description

  # Never delete a dataset that still holds tables, and never let a plan drop one silently.
  delete_contents_on_destroy = false

  lifecycle {
    prevent_destroy = true
  }
}
