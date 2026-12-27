# Inventory of project gc-job-intel (read-only listing, 2026-12-27)

Taken with `gcloud`, `bq` and `gcloud storage` list commands run by the project owner in Cloud Shell. Nothing was created,
changed or deleted. The project number is written `<PROJECT_NUMBER>` and the billing account ID is omitted on purpose.

"Terraform?" says whether the first Terraform change will manage the item. Terraform manages only what exists today.

## BigQuery
| Item | State | Terraform? |
|---|---|---|
| Datasets `jobs_raw`, `jobs_curated`, `jobs_ops`, `jobs_quality`, `jobs_staging`, `billing_export` | exist | yes (datasets only; location and settings to be confirmed, see "Still to confirm") |
| Tables and views (9 in `jobs_raw`, 41 in `jobs_curated`, 4 in `jobs_ops`, 2 in `billing_export`) | exist | no, created by the SQL and scripts in each module |
| `jobs_quality`, `jobs_staging` contents | not listed | no |
| Scheduled queries: `daily_risk_snapshot`, `gc-job-intel data quality gate`, `ops freshness check`, `ops model AUC check` | exist, all last runs SUCCEEDED, location `us-central1` | no (transfer configs; IDs kept out of the repo) |

## Cloud Storage
| Bucket | State | Terraform? |
|---|---|---|
| `gc-job-intel-lake` | exists, `US-CENTRAL1` | yes |
| `dataflow-staging-us-central1-<PROJECT_NUMBER>` | exists, created by Dataflow | no |
| `dataproc-staging-us-central1-<PROJECT_NUMBER>-<suffix>`, `dataproc-temp-us-central1-<PROJECT_NUMBER>-<suffix>` | exist, created by Dataproc | no |
| `cloud-ai-platform-<id>` | exists, created by Vertex AI | no |

## Pub/Sub
| Item | State | Terraform? |
|---|---|---|
| Topic `new-postings` | exists | yes |
| Subscriptions `new-postings-to-bq`, `new-postings-dataflow`, `new-postings-debug` | **deleted** (list is empty) | no |

## Service accounts (project `gc-job-intel`)
| Account | State | Terraform? |
|---|---|---|
| `gh-eval` | exists (used by GitHub Actions via Workload Identity) | no, kept out of scope |
| `ops-checker`, `dq-validator`, `beam-runner`, `composer-runner`, `datafusion-runner`, `bigtable-reader` | exist | yes |
| `vertex-trainer` | **deleted** (a stale `deleted:` member remains on `roles/bigquery.jobUser`) | no |
| Compute Engine default account | exists, created by Google | no |

## Project IAM (custom accounts only; incomplete, see below)
- `roles/aiplatform.user`: `gh-eval`
- `roles/bigquery.jobUser`: `beam-runner`, `composer-runner`, `datafusion-runner`, `dq-validator`, `ops-checker`, plus the deleted `vertex-trainer`
- `roles/composer.worker`: `composer-runner`
- `roles/dataflow.worker`: `beam-runner`
- Google-managed service agents also have roles; Terraform will not touch them.

The first listing stopped at 60 lines, so roles after `roles/dataform.serviceAgent` alphabetically (for example storage roles) were
not captured. A second listing is needed before `iam.tf` is written.

## Deleted or never created
| Service | State |
|---|---|
| Bigtable | no instances; API enabled |
| Composer | no environments; API enabled |
| Data Fusion | no instances; API enabled |
| Dataproc | no clusters; API enabled |
| Dataflow | no active jobs; API enabled |
| Vertex AI endpoints (`us-central1`) | none |
| Artifact Registry | API enabled, no repositories |
| Cloud Scheduler | API **not enabled**, never used |
| Cloud Run | API **not enabled** |

So `bigtable.tf` and `vertex.tf` would describe resources that do not exist today. If written, they stay behind flags that default
to off.

## Still to confirm before writing the Terraform
1. Full project IAM bindings for custom accounts (see above).
2. Dataset location and settings (default table expiration, labels, access entries) for each of the six datasets.
3. `gc-job-intel-lake` settings: storage class, uniform bucket-level access, versioning, lifecycle rules.
4. Topic `new-postings` settings (message retention).
