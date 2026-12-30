# Terraform for gc-job-intel

Describes the resources that **already exist** in project `gc-job-intel` (see `INVENTORY.md`) so they can be reviewed, versioned and
compared against reality. Nothing here has been applied. The goal of the first run is `terraform plan` showing the resources
being **imported** with no creates, no destroys and no in-place changes.

## What is managed
- BigQuery datasets (six) in `bigquery.tf`
- The data lake bucket `gc-job-intel-lake` in `storage.tf`
- The Pub/Sub topic `new-postings` in `pubsub.tf`
- Six custom service accounts in `service_accounts.tf`
- Additive project IAM bindings for those accounts in `iam.tf`
- `imports.tf` adopts all 23 existing resources; `outputs.tf` lists them

## What is not managed, on purpose
- Tables, views and scheduled queries (created by the SQL and scripts in each pipeline module; scheduled-query IDs stay out of the repo)
- Buckets created by Dataflow, Dataproc and Vertex AI, and Google-managed service agents
- The `gh-eval` service account and its Workload Identity setup, the project owner role, and the stale deleted `vertex-trainer` member
- Bigtable, Composer, Data Fusion, Dataproc, Dataflow and Vertex endpoints (none exist today; Terraform files for them are not written)
- Cloud Run and Artifact Registry, and the changes made for the demo's deploy on 2026-12-29 with `gcloud`, not Terraform: the Cloud Run, Artifact
  Registry and Cloud Build APIs; the `gc-job-intel-demo` image repository; the `gc-job-intel-demo` Cloud Run service (private); the `demo-runner`
  service account with `roles/aiplatform.user`; and `roles/artifactregistry.writer` on that repository for the account Cloud Build runs as.
  Adopting these into Terraform is a later change, after approval

## Safety choices
- Datasets, the bucket and the topic have `prevent_destroy = true`, so a plan that would delete one fails instead of proceeding.
- IAM uses `google_project_iam_member`, which adds one binding and never replaces the whole policy.
- No secrets, project number, owner email or billing account ID appear in these files. State files are git-ignored.

## Run it (Cloud Shell, in this folder)
```
terraform version        # needs 1.5 or newer
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
```
Read the plan summary. Expected: `N to import, 0 to add, 0 to change, 0 to destroy`. If it shows a change, send it for review; the
fix is to edit the `.tf` files to match reality, not to apply. **Do not run `terraform apply` without a reviewed plan and an explicit go-ahead.**

`terraform init` writes `.terraform.lock.hcl`. Commit that file; do not commit `.terraform/`, `tfplan` or any `terraform.tfstate*`.

## Remote state (not set up yet)
State is local and ignored by git. To move it to a versioned bucket later, create the bucket (an explicit, separate step), uncomment
the `backend "gcs"` block in `versions.tf`, and run `terraform init -migrate-state`.
