#!/usr/bin/env bash
# Record of the commands run on 2026-12-14 for Module 5 (policy tags). A log, not a script to re-run.
# Placeholders: <OWNER> = project owner's Google account.
P=gc-job-intel

# 1. Enable the API (free)
gcloud services enable datacatalog.googleapis.com --project=$P

# 2. Taxonomy in the same location as the datasets, with enforcement turned on
curl -s -X POST -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" \
  "https://datacatalog.googleapis.com/v1/projects/$P/locations/us-central1/taxonomies" \
  -d '{"displayName":"gc-job-intel-sensitivity","description":"Sensitivity labels for gc-job-intel columns","activatedPolicyTypes":["FINE_GRAINED_ACCESS_CONTROL"]}' > /tmp/tax.json
TAX=$(python3 -c "import json;print(json.load(open('/tmp/tax.json'))['name'])")

# 3. The tag
curl -s -X POST -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" \
  "https://datacatalog.googleapis.com/v1/$TAX/policyTags" \
  -d '{"displayName":"pii_text","description":"Free text that may contain names, emails or phone numbers"}' > /tmp/tag.json
TAG=$(python3 -c "import json;print(json.load(open('/tmp/tag.json'))['name'])")

# 4. Attach the tag: back up the schema, add policyTags to the named columns, update the table.
#    tagit <dataset.table> <column> [<column>...]  (skips anything that is not a base table)
#    Rollback: bq update $P:<dataset.table> ~/schema_backups/<dataset.table>.json
tagit() { t=$1; shift; if ! bq show --format=json $P:$t 2>/dev/null | grep -q '"type":"TABLE"'; then echo "$t is not a base table - SKIPPED"; return; fi
  bq show --schema --format=prettyjson $P:$t > ~/schema_backups/$t.json && cp ~/schema_backups/$t.json /tmp/s.json \
  && python3 /tmp/tagcols.py "$@" && bq update $P:$t /tmp/s_new.json && echo "updated $t"; }
# tagcols.py sets f["policyTags"] = {"names": [TAG]} on each named top-level column.
tagit jobs_raw.postings description
tagit jobs_curated.postings description
tagit jobs_curated.build3_resumes resume_text true_names

# 5. Let the owner read tagged columns (needed for the DLP step)
curl -s -X POST -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" \
  "https://datacatalog.googleapis.com/v1/$TAG:setIamPolicy" \
  -d '{"policy":{"bindings":[{"role":"roles/datacatalog.categoryFineGrainedReader","members":["user:<OWNER>"]}]}}'

# 6. Tests run as dq-validator with a temporary Token Creator grant (removed afterwards); see README T13-T16.
