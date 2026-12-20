#!/usr/bin/env bash
set -euo pipefail
gcloud bigtable instances delete gc-job-intel-bt --quiet
gcloud bigtable instances list
