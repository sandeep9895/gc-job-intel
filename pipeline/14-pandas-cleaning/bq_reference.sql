-- Module 8 reference: the aggregates the Pandas notebook reproduces, computed on the BigQuery curated layer.
-- Long format (metric, key, value) so the notebook can diff row by row. Read-only; scans a few columns of one table.
SELECT 'raw_rows' AS metric, '' AS key, CAST(COUNT(*) AS STRING) AS value FROM `gc-job-intel.jobs_raw.postings`
UNION ALL SELECT 'curated_rows', '', CAST(COUNT(*) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'distinct_company', '', CAST(COUNT(DISTINCT company_name) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'reposted_rows', '', CAST(COUNTIF(is_reposted) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'sum_days_open', '', CAST(SUM(days_open) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'avg_days_open', '', CAST(AVG(days_open) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'remote_rows', '', CAST(COUNTIF(is_remote) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'rows_by_work_type', IFNULL(work_type, 'NULL'), CAST(COUNT(*) AS STRING) FROM `gc-job-intel.jobs_curated.postings` GROUP BY work_type
UNION ALL SELECT 'rows_by_experience_level', IFNULL(experience_level, 'NULL'), CAST(COUNT(*) AS STRING) FROM `gc-job-intel.jobs_curated.postings` GROUP BY experience_level
UNION ALL SELECT 'min_listed_date', '', CAST(MIN(listed_date) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'max_listed_date', '', CAST(MAX(listed_date) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'normalized_salary_rows', '', CAST(COUNTIF(normalized_salary IS NOT NULL) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL SELECT 'avg_normalized_salary', '', CAST(AVG(normalized_salary) AS STRING) FROM `gc-job-intel.jobs_curated.postings`
UNION ALL
SELECT m, bucket, v FROM (
  SELECT
    CASE WHEN days_open = 0 THEN '1. Same day' WHEN days_open <= 7 THEN '2. 1-7 days'
         WHEN days_open <= 30 THEN '3. 8-30 days' ELSE '4. 30+ days' END AS bucket,
    COUNT(*) AS n, AVG(views) AS avg_views, AVG(applies) AS avg_applies,
    100 * SAFE_DIVIDE(SUM(applies), SUM(views)) AS rate
  FROM `gc-job-intel.jobs_curated.postings`
  WHERE applies IS NOT NULL AND views > 0
  GROUP BY bucket
), UNNEST([STRUCT('apply_n' AS m, CAST(n AS STRING) AS v), STRUCT('apply_avg_views', CAST(avg_views AS STRING)),
           STRUCT('apply_avg_applies', CAST(avg_applies AS STRING)), STRUCT('apply_rate_pct', CAST(rate AS STRING))])
