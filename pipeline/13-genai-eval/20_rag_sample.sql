-- Mini RAG, step 1: a 200-posting sample from jobs_curated.postings built so each test query has real matches:
-- 10 role families x up to 15 postings (title pattern, description over 300 characters, fixed hash order),
-- topped up to 200 with random other postings as distractors.
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.rag_sample` AS
WITH base AS (
  SELECT job_id, title, description,
    CASE
      WHEN LOWER(title) LIKE '%data analyst%' OR LOWER(title) LIKE '%business intelligence%' THEN 'data_analyst'
      WHEN LOWER(title) LIKE '%registered nurse%' OR REGEXP_CONTAINS(LOWER(title), r'\brn\b') THEN 'nurse'
      WHEN LOWER(title) LIKE '%accountant%' THEN 'accountant'
      WHEN LOWER(title) LIKE '%software engineer%' OR LOWER(title) LIKE '%backend%' THEN 'software_engineer'
      WHEN LOWER(title) LIKE '%marketing manager%' THEN 'marketing_manager'
      WHEN LOWER(title) LIKE '%customer service%' THEN 'customer_service'
      WHEN LOWER(title) LIKE '%financial analyst%' THEN 'financial_analyst'
      WHEN LOWER(title) LIKE '%project manager%' OR LOWER(title) LIKE '%scrum%' THEN 'project_manager'
      WHEN LOWER(title) LIKE '%sales associate%' THEN 'retail_sales'
      WHEN LOWER(title) LIKE '%administrative assistant%' OR LOWER(title) LIKE '%executive assistant%' THEN 'admin_assistant'
    END AS family
  FROM `gc-job-intel.jobs_curated.postings`
  WHERE description IS NOT NULL AND LENGTH(description) > 300
), fam AS (
  SELECT * EXCEPT (rn) FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY family ORDER BY FARM_FINGERPRINT(CAST(job_id AS STRING))) AS rn
    FROM base WHERE family IS NOT NULL
  ) WHERE rn <= 15
), other AS (
  SELECT * EXCEPT (rn) FROM (
    SELECT *, ROW_NUMBER() OVER (ORDER BY FARM_FINGERPRINT(CONCAT('x', CAST(job_id AS STRING)))) AS rn
    FROM base WHERE family IS NULL
  ) WHERE rn <= 200 - (SELECT COUNT(*) FROM fam)
)
SELECT job_id, title, description, IFNULL(family, 'other') AS family FROM fam
UNION ALL
SELECT job_id, title, description, 'other' FROM other;
