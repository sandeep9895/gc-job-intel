-- Mini RAG, step 2: a remote embedding model, embeddings for the 200 postings and the 10 queries.
-- Each posting is embedded as title + the first 3,000 characters of the description (about 1.5M characters in all).
CREATE OR REPLACE MODEL `gc-job-intel.jobs_curated.text_embedding`
  REMOTE WITH CONNECTION `gc-job-intel.us-central1.gemini_conn`
  OPTIONS (ENDPOINT = 'text-embedding-005');

CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.rag_embeddings` AS
SELECT job_id, title, family, content, ml_generate_embedding_result AS embedding, ml_generate_embedding_status AS status
FROM ML.GENERATE_EMBEDDING(
  MODEL `gc-job-intel.jobs_curated.text_embedding`,
  (SELECT job_id, title, family, CONCAT(title, '. ', SUBSTR(description, 1, 3000)) AS content
   FROM `gc-job-intel.jobs_curated.rag_sample`),
  STRUCT(TRUE AS flatten_json_output, 'RETRIEVAL_DOCUMENT' AS task_type));

CREATE OR REPLACE TABLE `gc-job-intel.jobs_curated.rag_query_embeddings` AS
SELECT qid, content AS query, ml_generate_embedding_result AS embedding, ml_generate_embedding_status AS status
FROM ML.GENERATE_EMBEDDING(
  MODEL `gc-job-intel.jobs_curated.text_embedding`,
  (SELECT * FROM UNNEST([
    STRUCT('Q01' AS qid, 'entry-level data analyst who uses SQL and Tableau' AS content),
    STRUCT('Q02', 'registered nurse, hospital, night shift'),
    STRUCT('Q03', 'accountant with month-end close experience'),
    STRUCT('Q04', 'software engineer building Python backends'),
    STRUCT('Q05', 'marketing manager for a consumer brand'),
    STRUCT('Q06', 'customer service representative, phone support'),
    STRUCT('Q07', 'financial analyst, forecasting and budgeting'),
    STRUCT('Q08', 'project manager with Agile or Scrum experience'),
    STRUCT('Q09', 'retail sales associate, part-time'),
    STRUCT('Q10', 'administrative assistant, scheduling and office support')])),
  STRUCT(TRUE AS flatten_json_output, 'RETRIEVAL_QUERY' AS task_type));
