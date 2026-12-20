#!/bin/bash
# Module 7, part A, step 3 (Cloud Shell): load the locked labels, parse the model output, print the evaluation.
set -e
bq load --replace --source_format=CSV --skip_leading_rows=1 \
  gc-job-intel:jobs_curated.eval_labels labels_all.csv id:STRING,rater:STRING,label:STRING
bq query --nouse_legacy_sql --location=us-central1 < 03_parse.sql
for f in 04_agreement.sql 05_confusion_and_consistency.sql 06_failures.sql; do
  echo; echo "=== $f"
  bq query --nouse_legacy_sql --format=pretty --max_rows=100 < $f
done
