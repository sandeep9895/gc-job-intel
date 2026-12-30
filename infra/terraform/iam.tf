# Additive bindings only (google_project_iam_member), so applying this can never remove
# an access that someone else holds. Each pair below matches a binding found in the
# 2026-12-27 inventory. Not managed here: owner, Google service agents, the BigQuery
# connection account, the gh-eval binding and the stale deleted vertex-trainer member.
locals {
  project_roles = {
    "beam-runner-bq-job-user"       = { sa = "beam-runner", role = "roles/bigquery.jobUser" }
    "composer-runner-bq-job-user"   = { sa = "composer-runner", role = "roles/bigquery.jobUser" }
    "datafusion-runner-bq-job-user" = { sa = "datafusion-runner", role = "roles/bigquery.jobUser" }
    "dq-validator-bq-job-user"      = { sa = "dq-validator", role = "roles/bigquery.jobUser" }
    "ops-checker-bq-job-user"       = { sa = "ops-checker", role = "roles/bigquery.jobUser" }
    "composer-runner-worker"        = { sa = "composer-runner", role = "roles/composer.worker" }
    "beam-runner-dataflow-worker"   = { sa = "beam-runner", role = "roles/dataflow.worker" }
    "datafusion-runner-runner"      = { sa = "datafusion-runner", role = "roles/datafusion.runner" }
    "datafusion-runner-dataproc"    = { sa = "datafusion-runner", role = "roles/dataproc.worker" }
    "demo-runner-vertex-user"       = { sa = "demo-runner", role = "roles/aiplatform.user" }
  }
}

resource "google_project_iam_member" "member" {
  for_each = local.project_roles

  project = var.project_id
  role    = each.value.role
  member  = "serviceAccount:${google_service_account.sa[each.value.sa].email}"
}
