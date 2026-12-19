-- Module 6, step 10: skew check computed in BigQuery from the endpoint's request log.
-- Why: Vertex Model Monitoring never produced a live skew result on this custom-container endpoint (see README),
-- so this measures the same thing myself on the 14,061 logged postings. It is MY re-implementation, not Vertex's
-- algorithm: it does not prove Vertex's own alert works.
-- Method: cut the log into traffic runs (a gap of more than 120 s starts a new run), then compare each run's
-- feature distribution with the training baseline (ghost_monitor_baseline, 99,172 rows).
--   categorical and boolean features: L-infinity distance (largest difference in any category's share)
--   numeric features: Jensen-Shannon divergence (log base 2, so 0 to 1) over the baseline's 10 quantile bins
-- Both are compared with 0.3, the threshold set on the Vertex monitoring job. Runs under 500 postings are left out
-- (that drops the single 200-posting correctness check).
-- Read-only: one query, no tables written.
CREATE TEMP FUNCTION bin_of(x FLOAT64, edges ARRAY<FLOAT64>) AS (
  IF(x IS NULL, 'NULL',
     CONCAT('bin', LPAD(CAST((SELECT COUNT(1) FROM UNNEST(edges) e WITH OFFSET o
                              WHERE o BETWEEN 1 AND 9 AND x > e) AS STRING), 2, '0')))
);

WITH
base AS (
  SELECT * FROM `gc-job-intel.jobs_curated.ghost_monitor_baseline`
),
q AS (
  SELECT
    APPROX_QUANTILES(CAST(description_length AS FLOAT64), 10) AS dl,
    APPROX_QUANTILES(CAST(company_other_postings AS FLOAT64), 10) AS cop,
    APPROX_QUANTILES(CAST(company_stale_rate_loo AS FLOAT64), 10) AS csr
  FROM base
),
base_long AS (
  SELECT s.f, s.v
  FROM base b CROSS JOIN q, UNNEST([
    STRUCT('description_length' AS f, bin_of(CAST(b.description_length AS FLOAT64), q.dl) AS v),
    STRUCT('company_other_postings', bin_of(CAST(b.company_other_postings AS FLOAT64), q.cop)),
    STRUCT('company_stale_rate_loo', bin_of(CAST(b.company_stale_rate_loo AS FLOAT64), q.csr)),
    STRUCT('experience_level', IFNULL(CAST(b.experience_level AS STRING), 'NULL')),
    STRUCT('work_type', IFNULL(CAST(b.work_type AS STRING), 'NULL')),
    STRUCT('application_type', IFNULL(CAST(b.application_type AS STRING), 'NULL')),
    STRUCT('is_remote', IFNULL(LOWER(CAST(b.is_remote AS STRING)), 'NULL')),
    STRUCT('has_salary', IFNULL(LOWER(CAST(b.has_salary AS STRING)), 'NULL')),
    STRUCT('is_senior_title', IFNULL(LOWER(CAST(b.is_senior_title AS STRING)), 'NULL'))
  ]) s
),
base_dist AS (
  SELECT f, v, COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY f) AS pb
  FROM base_long GROUP BY f, v
),
items AS (
  SELECT l.logging_time, l.deployed_model_id, p
  FROM `gc-job-intel.model_deployment_monitoring_7037081675708235776.serving_predict` l, UNNEST(l.request_payload) p
),
gapped AS (
  SELECT *, TIMESTAMP_DIFF(logging_time, LAG(logging_time) OVER (ORDER BY logging_time), SECOND) AS gap
  FROM items
),
runs AS (
  SELECT *, SUM(IF(gap > 120, 1, 0)) OVER (ORDER BY logging_time) AS run_id
  FROM gapped
),
run_info AS (
  SELECT run_id, MIN(logging_time) AS start_ts, COUNT(*) AS n_items, MIN(deployed_model_id) AS deployed_model_id
  FROM runs GROUP BY run_id HAVING COUNT(*) >= 500
),
run_long AS (
  SELECT r.run_id, s.f, s.v
  FROM runs r CROSS JOIN q, UNNEST([
    STRUCT('description_length' AS f, bin_of(SAFE_CAST(JSON_VALUE(r.p, '$.description_length') AS FLOAT64), q.dl) AS v),
    STRUCT('company_other_postings', bin_of(SAFE_CAST(JSON_VALUE(r.p, '$.company_other_postings') AS FLOAT64), q.cop)),
    STRUCT('company_stale_rate_loo', bin_of(SAFE_CAST(JSON_VALUE(r.p, '$.company_stale_rate_loo') AS FLOAT64), q.csr)),
    STRUCT('experience_level', IFNULL(JSON_VALUE(r.p, '$.experience_level'), 'NULL')),
    STRUCT('work_type', IFNULL(JSON_VALUE(r.p, '$.work_type'), 'NULL')),
    STRUCT('application_type', IFNULL(JSON_VALUE(r.p, '$.application_type'), 'NULL')),
    STRUCT('is_remote', IFNULL(LOWER(JSON_VALUE(r.p, '$.is_remote')), 'NULL')),
    STRUCT('has_salary', IFNULL(LOWER(JSON_VALUE(r.p, '$.has_salary')), 'NULL')),
    STRUCT('is_senior_title', IFNULL(LOWER(JSON_VALUE(r.p, '$.is_senior_title')), 'NULL'))
  ]) s
  WHERE r.run_id IN (SELECT run_id FROM run_info)
),
run_dist AS (
  SELECT run_id, f, v, COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY run_id, f) AS qr
  FROM run_long GROUP BY run_id, f, v
),
grid AS (
  SELECT ri.run_id, bd.f, bd.v FROM run_info ri CROSS JOIN base_dist bd
  UNION DISTINCT
  SELECT rd.run_id, rd.f, rd.v FROM run_dist rd JOIN run_info ri ON rd.run_id = ri.run_id
),
joined AS (
  SELECT g.run_id, g.f, IFNULL(b.pb, 0) AS pb, IFNULL(d.qr, 0) AS qr
  FROM grid g
  LEFT JOIN base_dist b ON b.f = g.f AND b.v = g.v
  LEFT JOIN run_dist d ON d.run_id = g.run_id AND d.f = g.f AND d.v = g.v
),
dist AS (
  SELECT run_id, f,
    IF(f IN ('description_length', 'company_other_postings', 'company_stale_rate_loo'),
       0.5 * SUM(IF(pb > 0, pb * LOG(pb / ((pb + qr) / 2)) / LN(2), 0))
       + 0.5 * SUM(IF(qr > 0, qr * LOG(qr / ((pb + qr) / 2)) / LN(2), 0)),
       MAX(ABS(pb - qr))) AS d
  FROM joined GROUP BY run_id, f
)
SELECT
  FORMAT_TIMESTAMP('%d %H:%M', ri.start_ts, 'America/New_York') AS start_et,
  ri.n_items AS items,
  RIGHT(ri.deployed_model_id, 4) AS model,
  ROUND(MAX(IF(f = 'description_length', d, NULL)), 2) AS desc_len,
  ROUND(MAX(IF(f = 'company_other_postings', d, NULL)), 2) AS other_post,
  ROUND(MAX(IF(f = 'company_stale_rate_loo', d, NULL)), 2) AS stale_rate,
  ROUND(MAX(IF(f = 'experience_level', d, NULL)), 2) AS exp_level,
  ROUND(MAX(IF(f = 'work_type', d, NULL)), 2) AS work_type,
  ROUND(MAX(IF(f = 'application_type', d, NULL)), 2) AS app_type,
  ROUND(MAX(IF(f = 'is_remote', d, NULL)), 2) AS remote,
  ROUND(MAX(IF(f = 'has_salary', d, NULL)), 2) AS salary,
  ROUND(MAX(IF(f = 'is_senior_title', d, NULL)), 2) AS senior,
  ARRAY_TO_STRING(ARRAY_AGG(IF(d > 0.3, f, NULL) IGNORE NULLS), ',') AS over_0_3
FROM dist JOIN run_info ri ON dist.run_id = ri.run_id
GROUP BY ri.run_id, ri.start_ts, ri.n_items, ri.deployed_model_id
ORDER BY ri.start_ts;
