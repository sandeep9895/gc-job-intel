# 10 - Cloud Data Fusion ELT (GCS CSV to BigQuery staging)

A batch pipeline built in the Cloud Data Fusion visual studio: it reads a CSV from Cloud Storage, cleans it in Wrangler, and loads a BigQuery staging table. This module exists to get hands-on with a visual, managed ETL tool and to compare it honestly with the code-first pipelines elsewhere in this repo (Composer, Beam, BigQuery SQL).

## What the pipeline does

`GCSFile` -> `Wrangler` -> `BigQuery` (sink)

| Stage | Setting |
|---|---|
| Source | `gs://gc-job-intel-datafusion/source/postings_000000000000.csv` (csv, quoted values on, first row as header) |
| Transform | Wrangler, five directives (below) |
| Sink | `jobs_staging.postings_df_staging`, operation insert, truncate table on, location us-central1 |

Wrangler directives, in order:

```
trim :company_name
filter-rows-on empty-or-null-columns :company_name
parse-timestamp :listed_time 'milliseconds'
parse-timestamp :expiry 'milliseconds'
set-type :normalized_salary double
```

The source CSV was produced from `jobs_raw.postings` with a BigQuery `EXPORT DATA` statement (123,849 rows, 16.08 MB).

Design decision: only rows with a blank company name are dropped. Rows missing experience level (about 28% in a 1,000-row Wrangler sample) or salary (about 70%) are kept, because dropping them would remove most of the data. These percentages come from the Wrangler preview sample, not from the full table.

## Measured results (run on Cloud Data Fusion 6.11.1, Basic edition, us-central1)

| Check | Result |
|---|---|
| Source rows (GCSFile out) | 123,849 |
| After Wrangler (rows out) | 122,130 |
| BigQuery sink (rows in) | 122,130 |
| Pipeline errors, all stages | 0 |
| Run duration | 9 min 26 s |
| `COUNT(*)` of `jobs_staging.postings_df_staging` | 122,130 |
| `COUNT(DISTINCT job_id)` | 122,130 (no duplicates) |
| Expected from SQL: `jobs_raw.postings` rows with non-blank company name | 122,130 |

Reconciliation: 123,849 source rows minus 1,719 blank-company rows = 122,130, which matches the staging table exactly.

Column types in the staging table: `job_id` INT64, `normalized_salary` FLOAT64, `listed_time` and `expiry` TIMESTAMP, all other columns STRING. BigQuery also lists a `_PARTITIONTIME` TIMESTAMP column that was not defined in the pipeline; this was observed but not investigated.

The exported pipeline JSON that produced this run is `gc_job_intel_postings_elt.json` in this folder (pipeline name `gc_job_intel_postings_elt_v3` in Data Fusion).

## What went wrong along the way

The pipeline took six runs to succeed. Five failed, for two different reasons.

1. **Permissions (first two runs).** Dataproc provisioning failed with "User not authorized to act as service account" for the project's default compute service account. Fix: grant the Data Fusion service agent `roles/iam.serviceAccountUser` on that account, and give the compute account `roles/datafusion.runner`. The compute account already had `roles/dataproc.worker`. This setup is not visible anywhere on the pipeline canvas.
2. **Stale sink schema (runs 3, 4 and 5).** After `set-type :normalized_salary double` was added to Wrangler, the BigQuery sink kept a saved schema with `normalized_salary` as string. The run then failed in the BigQuery stage with `UnresolvedUnionException: Not in union ["string","null"]: 72644.0 (field=normalized_salary)`. The data was correct; only the sink's saved schema was wrong. This was only found at runtime, after about 10 minutes of cluster time.
3. **Editing the exported JSON did not fix it.** I corrected the sink schema to double in the exported file and re-imported it. Exporting the deployed pipeline afterwards showed the sink's schema had gone back to string, while its input schema from Wrangler was double. I do not know which Studio step reverted it. What did work was deleting the BigQuery sink box, adding a new one from the Sink list, re-entering its settings, and checking the exported deployed JSON before running (all three sink schema entries were double).

## What the visual tool did well, and where it was harder than code

Observed in this build:

- The Wrangler preview shows real rows and per-column completeness before anything runs. That is how the missing-salary and missing-experience-level rates were found and how the "drop only blank company" decision was made.
- Wiring source, transform and sink took far less effort than writing the same flow by hand.
- Failures showed per-stage record counts (for example, 20 records in at the sink when the failure occurred), which helped locate the failing stage quickly.
- A deployed pipeline cannot be edited in place; changes mean Duplicate, Export or Import.
- A schema problem at the sink was invisible until runtime, and the saved sink schema could not be corrected by editing the exported file.
- Required IAM setup is not shown in the visual canvas.
- The pipeline definition is a large JSON file (about 180 lines for three stages, with schemas repeated several times), which is harder to code-review than a short script or SQL file.
- A Basic-edition instance takes about 15 minutes to create and bills for as long as it exists, so it was deleted after the run.

## Data Fusion vs code-first: my take

I'd use Data Fusion for fast, visible ingestion and cleanup, and code for anything that needs testing and review. In this build, the Wrangler preview showed me real rows and completeness before anything ran: company names were 100% filled and salary only about 30%, so I deliberately dropped only blank-company rows instead of deleting most of the data. Getting GCS to Wrangler to BigQuery connected took far less effort than writing the same flow by hand. But the failures cost me more than a code error would have. A BigQuery sink schema silently stayed on "string" after I converted salary to a double, and the run only failed minutes later, deep in the logs. An IAM permission the canvas never showed me also broke the first runs. A deployed pipeline can't be edited in place, and the whole thing is a JSON file that's hard to code-review. So for a one-off or analyst-friendly load I'd pick Data Fusion, and for a recurring production pipeline where logic must be tested and version-controlled, like my Beam job, I'd stay code-first.

## Limits and follow-ups

- Run once by hand; not scheduled or orchestrated. The exported JSON contains a default `schedule` field that was never enabled.
- The default compute service account also holds `roles/editor`, which is much broader than this pipeline needs. To be tightened in the IAM module.
- The Data Fusion instance was deleted after verification. The pipeline definition lives only in the exported JSON in this folder.
- Cost, from the Billing report for 2026-12-04 to 2026-12-15 (grouped by service): no Cloud Data Fusion line
  appears. Google's pricing page lists Basic edition at $1.80 per instance-hour with the first 120 hours per
  month per account free, which fits an instance that existed for about an hour (https://cloud.google.com/data-fusion/pricing).
  Pipeline runs are billed as Dataproc clusters. Compute Engine went from $0.05 (report to Dec 13) to $0.17 (report
  to Dec 15), with the new charge on Dec 13, the day of this run; that may be the Dataproc workers, but I have not
  confirmed it from a per-SKU breakdown. The report also shows no separate Dataproc line.
