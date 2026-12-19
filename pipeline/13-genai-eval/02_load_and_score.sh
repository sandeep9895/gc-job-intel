#!/bin/bash
# Module 7, part A, steps 1-2 (Cloud Shell): load the 30 pairs, then score each pair twice with the Build 1 fit-scoring prompt.
# Run only after labels_all.csv has been locked in the repo. About 60 Gemini calls, a few cents.
set -e
bq load --replace --source_format=CSV --skip_leading_rows=1 --allow_quoted_newlines \
  gc-job-intel:jobs_curated.eval_pairs pairs.csv id:STRING,resume:STRING,jd:STRING
bq query --nouse_legacy_sql --location=us-central1 < 02_score_pairs.sql
echo "scored rows:"
bq query --nouse_legacy_sql --format=pretty "SELECT COUNT(*) AS rows_scored, COUNTIF(ml_generate_text_status != '') AS with_error FROM \`gc-job-intel.jobs_curated.eval_scores\`"
