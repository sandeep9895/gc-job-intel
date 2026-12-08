"""gc-job-intel nightly pipeline as an Airflow DAG (Module 1).

load_raw -> build_curated -> data_quality_checks -> score_postings -> daily_snapshot -> notify

Writes only to *_airflow / *_composer / dq_history tables, so the tables used by the
scheduled query, model and dashboard are never overwritten while we compare the two.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator
from airflow.providers.google.cloud.transfers.gcs_to_bigquery import GCSToBigQueryOperator

PROJECT = "gc-job-intel"
LOCATION = "us-central1"
BUCKET = "gc-job-intel-lake"
SOURCE = "raw/source=linkedin_kaggle/ingest_date=2026-11-01/postings.csv"

# Same meaning as @run_date in the scheduled query: the day the run happens.
RUN_DATE = "{{ data_interval_end | ds }}"


def bq_task(task_id, sql):
    return BigQueryInsertJobOperator(
        task_id=task_id,
        location=LOCATION,
        project_id=PROJECT,
        configuration={"query": {"query": sql, "useLegacySql": False}},
    )


# Idempotent: CREATE OR REPLACE gives the same table however often it runs.
CURATED_SQL = f"""
CREATE OR REPLACE TABLE `{PROJECT}.jobs_curated.postings_airflow`
PARTITION BY listed_date
CLUSTER BY company_name, experience_level
AS
SELECT
  job_id,
  TRIM(company_name) AS company_name,
  TRIM(title) AS title,
  description,
  location,
  formatted_work_type AS work_type,
  formatted_experience_level AS experience_level,
  IFNULL(remote_allowed, 0) = 1 AS is_remote,
  application_type,
  views,
  applies,
  normalized_salary,
  TIMESTAMP_MILLIS(CAST(original_listed_time AS INT64)) AS original_listed_at,
  TIMESTAMP_MILLIS(CAST(listed_time AS INT64)) AS listed_at,
  DATE(TIMESTAMP_MILLIS(CAST(listed_time AS INT64))) AS listed_date,
  TIMESTAMP_MILLIS(CAST(expiry AS INT64)) AS expires_at,
  TIMESTAMP_MILLIS(CAST(closed_time AS INT64)) AS closed_at,
  listed_time > original_listed_time AS is_reposted,
  TIMESTAMP_DIFF(
    TIMESTAMP_MILLIS(CAST(listed_time AS INT64)),
    TIMESTAMP_MILLIS(CAST(original_listed_time AS INT64)),
    DAY) AS days_open,
  CURRENT_TIMESTAMP() AS _loaded_at
FROM `{PROJECT}.jobs_raw.postings_airflow`
QUALIFY ROW_NUMBER() OVER (PARTITION BY job_id ORDER BY listed_time DESC) = 1
"""

# A failed ASSERT fails the task, which stops everything downstream.
QUALITY_SQL = f"""
CREATE TABLE IF NOT EXISTS `{PROJECT}.jobs_curated.dq_history` (
  run_date DATE, row_count INT64);

ASSERT (SELECT COUNT(*) FROM `{PROJECT}.jobs_curated.postings_airflow`) > 0
  AS 'curated table is empty';

ASSERT (
  SELECT COUNTIF(job_id IS NULL) = 0
     AND COUNTIF(listed_at IS NULL) = 0
     AND SAFE_DIVIDE(COUNTIF(title IS NULL), COUNT(*)) <= 0.001
     AND SAFE_DIVIDE(COUNTIF(company_name IS NULL), COUNT(*)) <= 0.05
  FROM `{PROJECT}.jobs_curated.postings_airflow`
) AS 'null rate too high in a key column';

-- Fail if rows dropped more than 20% against the latest earlier run (passes on the first run).
ASSERT (
  SELECT COUNT(*) FROM `{PROJECT}.jobs_curated.postings_airflow`
) >= 0.8 * IFNULL((
  SELECT row_count FROM `{PROJECT}.jobs_curated.dq_history`
  WHERE run_date < DATE '{RUN_DATE}'
  ORDER BY run_date DESC LIMIT 1), 0)
  AS 'row count dropped more than 20%';

DELETE FROM `{PROJECT}.jobs_curated.dq_history` WHERE run_date = DATE '{RUN_DATE}';
INSERT INTO `{PROJECT}.jobs_curated.dq_history`
SELECT DATE '{RUN_DATE}', COUNT(*) FROM `{PROJECT}.jobs_curated.postings_airflow`;
"""

# Scores with the existing model. No nightly retraining: the source file is static,
# and a retrained model would break the comparison with the scheduled query.
SCORE_SQL = f"""
CREATE OR REPLACE TABLE `{PROJECT}.jobs_curated.posting_scores_airflow` AS
SELECT
  job_id,
  company_name,
  is_stale AS actual_is_stale,
  p.prob AS stale_score,
  CASE
    WHEN p.prob >= 0.99 THEN '1. High'
    WHEN p.prob >= 0.74 THEN '2. Medium'
    ELSE '3. Low'
  END AS risk_tier
FROM ML.PREDICT(
  MODEL `{PROJECT}.jobs_curated.ghost_model_v1`,
  (SELECT * FROM `{PROJECT}.jobs_curated.ghost_training`)),
UNNEST(predicted_is_stale_probs) AS p
WHERE p.label = TRUE
"""

# Delete-then-insert for one day. Counts only postings first sent before 05:00 UTC on
# that day (when the scheduled query runs), so a past date can be rebuilt. Rows with no
# sent_at cannot be dated, so they are counted on every date.
SNAPSHOT_SQL = f"""
CREATE TABLE IF NOT EXISTS `{PROJECT}.jobs_curated.daily_risk_snapshot_composer` (
  snapshot_date DATE, risk_tier STRING, postings INT64);

BEGIN TRANSACTION;
DELETE FROM `{PROJECT}.jobs_curated.daily_risk_snapshot_composer`
WHERE snapshot_date = DATE '{RUN_DATE}';

INSERT INTO `{PROJECT}.jobs_curated.daily_risk_snapshot_composer`
SELECT DATE '{RUN_DATE}', s.risk_tier, COUNT(*)
FROM `{PROJECT}.jobs_curated.stream_scored` AS s
JOIN (
  SELECT job_id, MIN(TIMESTAMP(sent_at)) AS first_sent_at
  FROM `{PROJECT}.jobs_raw.postings_stream`
  GROUP BY job_id
) AS f USING (job_id)
WHERE f.first_sent_at IS NULL  -- untimestamped rows are counted by the scheduled query too
   OR f.first_sent_at < TIMESTAMP_ADD(TIMESTAMP(DATE '{RUN_DATE}'), INTERVAL 5 HOUR)
GROUP BY s.risk_tier;
COMMIT TRANSACTION;
"""


def log_success(run_date):
    # Log line only. Email or chat alerts belong to Module 9.
    print(f"gc-job-intel nightly pipeline succeeded for {run_date}")


default_args = {
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
}

with DAG(
    dag_id="gc_job_intel_nightly",
    start_date=datetime(2026, 12, 1),
    schedule="0 5 * * *",
    catchup=False,
    max_active_runs=1,  # runs share tables, so never overlap them
    default_args=default_args,
    tags=["gc-job-intel"],
) as dag:
    load_raw = GCSToBigQueryOperator(
        task_id="load_raw",
        bucket=BUCKET,
        source_objects=[SOURCE],
        destination_project_dataset_table=f"{PROJECT}.jobs_raw.postings_airflow",
        source_format="CSV",
        autodetect=True,
        skip_leading_rows=1,
        allow_quoted_newlines=True,
        max_bad_records=100,
        write_disposition="WRITE_TRUNCATE",
        location=LOCATION,
        project_id=PROJECT,
    )
    build_curated = bq_task("build_curated", CURATED_SQL)
    data_quality_checks = bq_task("data_quality_checks", QUALITY_SQL)
    score_postings = bq_task("score_postings", SCORE_SQL)
    daily_snapshot = bq_task("daily_snapshot", SNAPSHOT_SQL)
    notify = PythonOperator(
        task_id="notify", python_callable=log_success, op_kwargs={"run_date": RUN_DATE}
    )

    load_raw >> build_curated >> data_quality_checks >> score_postings >> daily_snapshot >> notify
