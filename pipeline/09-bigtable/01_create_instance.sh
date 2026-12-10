#!/usr/bin/env bash
# BILLS HOURLY while it exists (about $0.65 per node-hour, 1 node). Delete with 04_delete_instance.sh.
set -euo pipefail
gcloud bigtable instances create gc-job-intel-bt \
  --display-name="gc-job-intel serving" \
  --cluster-config=id=gc-job-intel-bt-c1,zone=us-central1-b,nodes=1
gcloud bigtable instances tables create ghost_scores --instance=gc-job-intel-bt --column-families=risk
