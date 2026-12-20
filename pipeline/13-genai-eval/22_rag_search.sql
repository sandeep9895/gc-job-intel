-- Mini RAG, step 3: top-5 postings per query by cosine distance (brute force over 200 rows, no index needed).
-- The result is the sheet for manual relevance judging: 10 queries x 5 results = 50 rows.
CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.rag_results` AS
WITH vs AS (
  SELECT query.qid AS qid, query.query AS query, base.job_id AS job_id, base.title AS title, base.family AS family,
         SUBSTR(base.content, 1, 280) AS snippet, distance
  FROM VECTOR_SEARCH(
    TABLE `gc-job-intel.jobs_curated.rag_embeddings`, 'embedding',
    TABLE `gc-job-intel.jobs_curated.rag_query_embeddings`, 'embedding',
    top_k => 5, distance_type => 'COSINE')
)
SELECT qid, query, ROW_NUMBER() OVER (PARTITION BY qid ORDER BY distance) AS rank,
       job_id, title, family, ROUND(distance, 3) AS distance, snippet
FROM vs
ORDER BY qid, rank;
