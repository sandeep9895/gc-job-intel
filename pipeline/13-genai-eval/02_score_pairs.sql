-- Module 7, part A: score each of the 30 pairs twice (run 1 and run 2) with the SAME prompt as Build 1
-- (genai-builds/build1_fit_scoring.sql): objective screener, bias guard, anchored 1-10 rubric, JSON out.
-- Only the resume and the job text change per row.
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.eval_scores` AS
SELECT *
FROM ML.GENERATE_TEXT(
  MODEL `gc-job-intel.jobs_curated.gemini_flash`,
  (
    SELECT
      p.id, r AS run,
      CONCAT('''You are an objective hiring screener. Score how well the candidate fits the job.
Judge ONLY skills, experience and qualifications. Ignore name, age, gender, ethnicity, school prestige and employment gaps.

Scoring rubric:
9-10 = meets nearly all requirements; 7-8 = meets most, minor gaps;
4-6 = partial fit, important gaps; 1-3 = little or no fit.

Return ONLY valid JSON with exactly these keys:
- "score": integer 1-10
- "reason": one or two plain-English sentences a recruiter can read in 10 seconds
- "matched_skills": array of requirements the candidate clearly meets
- "missing_skills": array of key requirements the candidate lacks
Use only the resume and posting below. Never assume experience the resume does not state.

CANDIDATE RESUME:
''', p.resume, '''

JOB POSTING:
''', p.jd) AS prompt
    FROM `gc-job-intel.jobs_curated.eval_pairs` p
    CROSS JOIN UNNEST([1, 2]) AS r
  ),
  STRUCT(0.0 AS temperature, 1024 AS max_output_tokens, TRUE AS flatten_json_output)
);
