#!/usr/bin/env bash
# Module 9 step 2 (Cloud Shell): schedule the two checks as ops-checker. Create them from the command line, not the console:
# a console-made schedule landed in the wrong location during Module 5.
# A new scheduled query also runs once straight away.
set -e
P=gc-job-intel
SA=ops-checker@$P.iam.gserviceaccount.com
cat 04a_record_auc.sql 04b_auc_check.sql > /tmp/auc_job.sql
cp 05_freshness_check.sql /tmp/freshness_job.sql
mk() {  # name, schedule, sql file
  bq mk --transfer_config --location=us-central1 --project_id=$P --data_source=scheduled_query \
    --display_name="$1" --schedule="$2" --service_account_name=$SA \
    --params="$(python3 -c 'import json,sys; print(json.dumps({"query": open(sys.argv[1]).read()}))' "$3")"
}
mk "ops freshness check" "every day 06:00" /tmp/freshness_job.sql
mk "ops model AUC check" "every monday 06:30" /tmp/auc_job.sql
