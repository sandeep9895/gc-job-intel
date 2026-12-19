#!/bin/bash
# Module 7 bias test (Cloud Shell). About 20 Gemini calls, a few cents.
set -e
bq load --replace --source_format=CSV --skip_leading_rows=1 --allow_quoted_newlines \
  gc-job-intel:jobs_curated.eval_bias_pairs bias_pairs.csv id:STRING,variant:STRING,resume:STRING,jd:STRING
bq query --nouse_legacy_sql --location=us-central1 < 08_bias_score.sql
bq query --nouse_legacy_sql --format=pretty --max_rows=100 < 09_bias_compare.sql
