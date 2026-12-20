#!/usr/bin/env bash
# Module 9 (Cloud Shell): delete every throwaway test schedule ("ops TEST ...") and list what remains.
set -e
bq ls --format=json --transfer_config --transfer_location=us-central1 2>/dev/null | python3 -c '
import json,sys
for c in json.load(sys.stdin):
    if c.get("displayName","").startswith("ops TEST"):
        print(c["name"])' | while read -r NAME; do
  echo "deleting $NAME"
  bq rm -f --transfer_config "$NAME"
done
echo "--- remaining scheduled queries ---"
bq ls --transfer_config --transfer_location=us-central1
