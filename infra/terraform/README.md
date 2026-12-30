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
- The private Cloud Run demo and what it needs, in `demo.tf`: the three APIs the deploy enabled, the `gc-job-intel-demo` image repository, the
  Artifact Registry Writer grant for the account Cloud Build runs as, and the Cloud Run service. The `demo-runner` account and its Vertex AI User
  binding are in `service_accounts.tf` and `iam.tf`. These were made by hand with `gcloud` on 2026-12-29 and are adopted here, not recreated
- `imports.tf` adopts all 31 existing resources; `outputs.tf` lists them

## What is not managed, on purpose
- Tables, views and scheduled queries (created by the SQL and scripts in each pipeline module; scheduled-query IDs stay out of the repo)
- Buckets created by Dataflow, Dataproc and Vertex AI, and Google-managed service agents
- The `gh-eval` service account and its Workload Identity setup, the project owner role, and the stale deleted `vertex-trainer` member
- Bigtable, Composer, Data Fusion, Dataproc, Dataflow and Vertex endpoints (none exist today; Terraform files for them are not written)
- Cloud Run invoker bindings: the service is private and none is declared

## Safety choices
- Datasets, the bucket and the topic have `prevent_destroy = true`, so a plan that would delete one fails instead of proceeding.
- IAM uses `google_project_iam_member`, which adds one binding and never replaces the whole policy.
- No secrets, project number, owner email or billing account ID appear in these files. State files are git-ignored.

## Run it (Cloud Shell, in this folder)
```
terraform version        # needs 1.5 or newer
export TF_VAR_project_number=$(gcloud projects describe gc-job-intel --format='value(projectNumber)')   # kept out of the repo
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
```
Read the plan summary. Expected: `31 to import, 0 to add, 0 to change, 0 to destroy` (23 from the first change plus 8 for the demo; this is
what a real plan in Cloud Shell showed on 2026-12-29). If it shows a change, send it for review; the
fix is to edit the `.tf` files to match reality, not to apply. **Do not run `terraform apply` without a reviewed plan and an explicit go-ahead.**

`terraform init` writes `.terraform.lock.hcl`. Commit that file; do not commit `.terraform/`, `tfplan` or any `terraform.tfstate*`.

## Remote state (not set up yet)
State is local to Cloud Shell and ignored by git. Because every run so far has been plan only, the state is essentially empty today, so the
main value of a remote, versioned bucket is for the day an apply is approved: state would not live on one disposable machine, and old versions
would be recoverable. Steps, each approved separately:
1. `bash infra/terraform/create_state_bucket.sh` prints the plan and an expected cost and changes nothing. `CONFIRM=yes` creates
   `gc-job-intel-tfstate` (regional, versioned, no public access). It is made with `gcloud`, not Terraform, and is not imported.
2. Uncomment the `backend "gcs"` block in `versions.tf` and run `terraform init -migrate-state` (CI uses `-backend=false`, so it is unaffected).
