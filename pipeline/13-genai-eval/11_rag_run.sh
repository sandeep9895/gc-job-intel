#!/bin/bash
# Module 7, part B (Cloud Shell): build the 200-posting sample, embed it and the 10 queries, run vector search, export 50 results.
# About 210 embedding calls, a few cents.
set -e
Q="bq query --nouse_legacy_sql --location=us-central1"
$Q < 20_rag_sample.sql
echo "=== sample size per family"
$Q --format=pretty "SELECT family, COUNT(*) AS postings FROM \`gc-job-intel.jobs_curated.rag_sample\` GROUP BY family ORDER BY family"
$Q < 21_rag_embed.sql
echo "=== embeddings made (rows, errors)"
$Q --format=pretty "SELECT COUNT(*) AS rows_, COUNTIF(status != '') AS errors FROM \`gc-job-intel.jobs_curated.rag_embeddings\` UNION ALL SELECT COUNT(*), COUNTIF(status != '') FROM \`gc-job-intel.jobs_curated.rag_query_embeddings\`"
$Q < 22_rag_search.sql
bq query --nouse_legacy_sql --location=us-central1 --format=csv --max_rows=100 "SELECT * FROM \`gc-job-intel.jobs_curated.rag_results\` ORDER BY qid, rank" > rag_results.csv
echo "=== rag_results.csv rows (expect 51 with header):"; wc -l rag_results.csv
