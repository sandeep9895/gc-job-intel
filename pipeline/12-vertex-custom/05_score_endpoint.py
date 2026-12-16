"""Module 6, step 5: score 100 holdout postings through the Vertex endpoint and through BigQuery ML,
compare AUC, and time the endpoint. Run in Cloud Shell: python3 05_score_endpoint.py ENDPOINT_ID
The 100 postings are 50 stale + 50 not stale from the fixed holdout (the holdout is 1.8% stale, so a plain
random 100 would hold about 2 stale rows and an AUC would mean nothing)."""
import json, subprocess, sys, time, urllib.request

PROJECT, REGION = "gc-job-intel", "us-central1"
ENDPOINT_ID = sys.argv[1]
FEATURES = ["description_length", "company_other_postings", "company_stale_rate_loo", "experience_level",
            "work_type", "application_type", "is_remote", "has_salary", "is_senior_title"]
BOOLS = {"is_remote", "has_salary", "is_senior_title"}

SAMPLE = f"""
SELECT * EXCEPT (rn) FROM (
  SELECT job_id, is_stale, {', '.join(FEATURES)},
         ROW_NUMBER() OVER (PARTITION BY is_stale ORDER BY FARM_FINGERPRINT(CONCAT(CAST(job_id AS STRING), 'x'))) AS rn
  FROM `{PROJECT}.jobs_curated.ghost_training_split` WHERE is_holdout)
WHERE rn <= 50"""
BQML = f"""
SELECT job_id, (SELECT prob FROM UNNEST(predicted_is_stale_probs) WHERE label = TRUE) AS p
FROM ML.PREDICT(MODEL `{PROJECT}.jobs_curated.ghost_model_v1_fixedsplit`, ({SAMPLE}))"""


def bq(sql):
    out = subprocess.run(["bq", "query", "--use_legacy_sql=false", f"--location={REGION}", "--format=json",
                          "--max_rows=1000", sql], capture_output=True, text=True, check=True).stdout
    return json.loads(out[out.index("["):])


def clean(v):
    if v is None:
        return None
    if isinstance(v, str) and v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def auc(labels, scores):
    """Probability a random stale posting scores above a random non-stale one (ties count half)."""
    pos = [s for l, s in zip(labels, scores) if l]
    neg = [s for l, s in zip(labels, scores) if not l]
    return sum((p > n) + 0.5 * (p == n) for p in pos for n in neg) / (len(pos) * len(neg))


rows = bq(SAMPLE)
labels = [str(r["is_stale"]).lower() == "true" for r in rows]
instances = [{k: clean(r.get(k)) for k in FEATURES} for r in rows]
print(f"sampled {len(rows)} postings, {sum(labels)} stale")

token = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True, check=True).stdout.strip()
url = (f"https://{REGION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}"
       f"/endpoints/{ENDPOINT_ID}:predict")


def call(batch):
    req = urllib.request.Request(url, data=json.dumps({"instances": batch}).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read())
    return body["predictions"], (time.perf_counter() - t0) * 1000


call(instances[:1])                       # warm-up request, not counted
scores, lat = [], []
for inst in instances:                    # 100 single-posting requests
    p, ms = call([inst])
    scores.append(p[0]); lat.append(ms)
_, batch_ms = call(instances)             # one request with all 100
lat.sort()
pct = lambda q: lat[min(len(lat) - 1, int(q * len(lat)))]

bq_by_id = {r["job_id"]: float(r["p"]) for r in bq(BQML)}
bq_scores = [bq_by_id[r["job_id"]] for r in rows]
diff = max(abs(a - b) for a, b in zip(scores, bq_scores))

res = {"n": len(rows), "stale": sum(labels),
       "endpoint_auc": round(auc(labels, scores), 4), "bqml_auc": round(auc(labels, bq_scores), 4),
       "latency_ms_single": {"median": round(pct(0.5), 1), "p95": round(pct(0.95), 1), "max": round(lat[-1], 1)},
       "latency_ms_batch_of_100": round(batch_ms, 1),
       "max_abs_diff_endpoint_vs_bqml_probability": round(diff, 4)}
print(json.dumps(res, indent=2))
