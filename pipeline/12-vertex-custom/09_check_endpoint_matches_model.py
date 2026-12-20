"""Module 6, step 9: does the deployed endpoint give the same answers as the model the training job saved?
Usage (Cloud Shell): python3 09_check_endpoint_matches_model.py ENDPOINT_ID [N_ROWS]
Needs: pip install scikit-learn==1.6.1 pandas joblib   (same scikit-learn version as the container)
Takes N holdout postings (default 200), scores them offline with gs://gc-job-intel-vertex/ghost-v1/model/model.joblib,
sends the same postings to the endpoint in one request, and prints the largest difference between the two.
prepare() below is a copy of trainer/features.py so this file runs on its own."""
import json, subprocess, sys, urllib.request
import joblib
import pandas as pd

PROJECT, REGION = "gc-job-intel", "us-central1"
MODEL_URI = "gs://gc-job-intel-vertex/ghost-v1/model/model.joblib"
ENDPOINT_ID = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 200

NUMERIC = ["description_length", "company_other_postings", "company_stale_rate_loo"]
CATEGORICAL = ["experience_level", "work_type", "application_type", "is_remote", "has_salary", "is_senior_title"]
FEATURES = NUMERIC + CATEGORICAL


def clean(v):
    if isinstance(v, str) and v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def prepare(df):
    out = pd.DataFrame(index=df.index)
    for c in NUMERIC:
        out[c] = pd.to_numeric(df[c] if c in df.columns else pd.Series([None] * len(df), index=df.index),
                               errors="coerce")
    for c in CATEGORICAL:
        col = df[c] if c in df.columns else pd.Series([None] * len(df), index=df.index)
        out[c] = col.map(lambda v: "NULL" if pd.isna(v) else str(v))
    return out[FEATURES]


def main():
    subprocess.run(["gsutil", "-q", "cp", MODEL_URI, "/tmp/model.joblib"], check=True)
    model = joblib.load("/tmp/model.joblib")

    sql = (f"SELECT {', '.join(FEATURES)} FROM `{PROJECT}.jobs_curated.ghost_training_split` "
           f"WHERE is_holdout ORDER BY FARM_FINGERPRINT(CAST(job_id AS STRING)) LIMIT {N}")
    out = subprocess.run(["bq", "query", "--use_legacy_sql=false", f"--location={REGION}", "--format=json",
                          f"--max_rows={N}", sql], capture_output=True, text=True, check=True).stdout
    rows = [{k: clean(v) for k, v in r.items()} for r in json.loads(out[out.index("["):])]
    n_null = sum(1 for r in rows if any(v is None for v in r.values()))

    offline = model.predict_proba(prepare(pd.DataFrame(rows)))[:, 1]

    token = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True,
                           check=True).stdout.strip()
    url = (f"https://{REGION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}"
           f"/endpoints/{ENDPOINT_ID}:predict")
    req = urllib.request.Request(url, data=json.dumps({"instances": rows}).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        online = json.loads(r.read())["predictions"]

    diffs = [abs(a - b) for a, b in zip(offline, online)]
    print(f"rows={len(rows)} rows_with_a_null={n_null} endpoint_returned={len(online)}")
    print(f"max_abs_diff={max(diffs):.3e} mean_abs_diff={sum(diffs) / len(diffs):.3e}")
    print("RESULT:", "MATCH" if len(online) == len(rows) and max(diffs) < 1e-6 else "MISMATCH")


if __name__ == "__main__":
    main()
