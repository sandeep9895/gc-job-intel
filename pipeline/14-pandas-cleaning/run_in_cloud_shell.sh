#!/bin/bash
# Module 8 (Cloud Shell): copy the raw CSV, compute the BigQuery reference numbers, run the cleaning notebook, print the diff.
# Cost: about $0 (one 0.5 GB copy inside Google's network, one small read-only BigQuery query).
set -e
gcloud storage cp "gs://gc-job-intel-lake/raw/source=linkedin_kaggle/ingest_date=2026-11-01/postings.csv" postings.csv
ls -l postings.csv
bq query --nouse_legacy_sql --location=us-central1 --format=csv --max_rows=1000 < bq_reference.sql > bq_aggregates.csv
echo "reference rows (expect about 40):"; wc -l bq_aggregates.csv
python3 -c "import pandas, numpy; print('pandas', pandas.__version__)" 2>/dev/null || pip install --user -q pandas numpy
export RAW_CSV=postings.csv
export PATH="$HOME/.local/bin:$PATH"
if python3 -c "import nbconvert, ipykernel" 2>/dev/null || pip install --user -q nbconvert ipykernel nbformat; then
  python3 -m nbconvert --to notebook --execute clean_postings.ipynb --output executed.ipynb
  python3 - <<'PY'
import nbformat
nb = nbformat.read("executed.ipynb", 4)
for c in nb.cells:
    if c.cell_type == "code":
        for o in c.get("outputs", []):
            t = o.get("text") or o.get("data", {}).get("text/plain", "")
            if t: print(t[:1500]); print("-" * 40)
PY
else
  python3 clean_postings.py
fi
