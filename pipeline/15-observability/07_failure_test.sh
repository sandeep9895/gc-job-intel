#!/usr/bin/env bash
# Module 9 step 3 (Cloud Shell): simulate a failure of one check so the existing log alert fires.
# Usage: bash 07_failure_test.sh freshness   |   bash 07_failure_test.sh auc
# Creates ONE throwaway scheduled query (same service account as the real checks) whose ASSERT is built to fail.
# It runs once straight away. Delete it afterwards with: bash 08_cleanup_tests.sh
# The real checks and the data are not touched: the AUC test does not write to the history table.
set -e
P=gc-job-intel
SA=ops-checker@$P.iam.gserviceaccount.com
case "$1" in
  freshness)
    NAME="ops TEST freshness failure (throwaway)"
    # ask for a snapshot dated tomorrow: none can exist, which is what a missed nightly run looks like
    sed "s/CURRENT_DATE('UTC')/DATE_ADD(CURRENT_DATE('UTC'), INTERVAL 1 DAY)/" 05_freshness_check.sql > /tmp/test_job.sql ;;
  auc)
    NAME="ops TEST AUC failure (throwaway)"
    # raise the threshold above any real AUC: both models (0.90 and 0.94) are now "below" it
    sed "s/>= 0.85/>= 0.99/" 04b_auc_check.sql > /tmp/test_job.sql ;;
  *) echo "usage: bash 07_failure_test.sh freshness|auc"; exit 1 ;;
esac
grep -n "ASSERT\|0.99\|INTERVAL 1 DAY" /tmp/test_job.sql
bq mk --transfer_config --location=us-central1 --project_id=$P --data_source=scheduled_query \
  --display_name="$NAME" --schedule="every day 06:00" --service_account_name=$SA \
  --params="$(python3 -c 'import json,sys; print(json.dumps({"query": open(sys.argv[1]).read()}))' /tmp/test_job.sql)"
echo "created throwaway: $NAME (it runs once now and should FAIL)"
