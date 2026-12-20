-- ops-checker may read the curated data it checks and write only to jobs_ops.
GRANT `roles/bigquery.dataViewer` ON SCHEMA `gc-job-intel.jobs_curated` TO "serviceAccount:ops-checker@gc-job-intel.iam.gserviceaccount.com";
GRANT `roles/bigquery.dataEditor` ON SCHEMA `gc-job-intel.jobs_ops` TO "serviceAccount:ops-checker@gc-job-intel.iam.gserviceaccount.com";
