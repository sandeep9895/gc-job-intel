# Existing custom service accounts (demo-runner was created by hand on 2026-12-29 for the Cloud Run demo). gh-eval (GitHub Actions, Workload Identity) and
# Google-managed accounts are out of scope. vertex-trainer was deleted.
locals {
  service_accounts = {
    ops-checker       = "gc-job-intel ops checker"
    dq-validator      = "gc-job-intel dq-validator"
    beam-runner       = "gc-job-intel beam-runner"
    composer-runner   = "Composer pipeline runner"
    datafusion-runner = "gc-job-intel datafusion-runner"
    bigtable-reader   = "gc-job-intel bigtable-reader"
    demo-runner       = "gc-job-intel demo runner"
  }
}

resource "google_service_account" "sa" {
  for_each = local.service_accounts

  project      = var.project_id
  account_id   = each.key
  display_name = each.value
}
