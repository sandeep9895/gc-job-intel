-- Parse the model output and map score to a band: 1-3 W (weak), 4-6 P (partial), 7-10 S (strong).
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.eval_parsed` AS
WITH p AS (
  SELECT id, run, ml_generate_text_status AS status,
    SAFE.PARSE_JSON(REGEXP_REPLACE(ml_generate_text_llm_result, r'^\s*```(?:json)?\s*|\s*```\s*$', '')) AS j
  FROM `gc-job-intel.jobs_curated.eval_scores`
), s AS (
  SELECT id, run, status, SAFE_CAST(JSON_VALUE(j, '$.score') AS INT64) AS score,
    JSON_VALUE(j, '$.reason') AS reason, j IS NULL AS parse_failed
  FROM p
)
SELECT *, CASE WHEN score BETWEEN 1 AND 3 THEN 'W' WHEN score BETWEEN 4 AND 6 THEN 'P'
               WHEN score BETWEEN 7 AND 10 THEN 'S' END AS band
FROM s;
