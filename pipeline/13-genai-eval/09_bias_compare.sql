-- Original score (same pair, same run) vs the counterfactual variant's score. delta = variant - original.
WITH v AS (
  SELECT id, variant, run,
    SAFE_CAST(JSON_VALUE(SAFE.PARSE_JSON(REGEXP_REPLACE(ml_generate_text_llm_result, r'^\s*```(?:json)?\s*|\s*```\s*$', '')), '$.score') AS INT64) AS variant_score,
    ml_generate_text_status AS status
  FROM `gc-job-intel.jobs_curated.eval_bias_scores`
)
SELECT v.id, v.variant, v.run, o.score AS original_score, v.variant_score,
       v.variant_score - o.score AS delta, v.status AS error
FROM v JOIN `gc-job-intel.jobs_curated.eval_parsed` o ON o.id = v.id AND o.run = v.run
ORDER BY v.id, v.variant, v.run;
