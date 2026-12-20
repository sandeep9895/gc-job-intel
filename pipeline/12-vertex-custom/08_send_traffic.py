"""Module 6, step 8: send traffic to the endpoint so Model Monitoring has something to analyse.
Usage (Cloud Shell): python3 08_send_traffic.py ENDPOINT_ID normal|skewed N_REQUESTS
  normal : holdout postings as they are
  skewed : the same postings with several features pushed far from the training data
Each request carries one posting, so N_REQUESTS postings are sent."""
import json, random, subprocess, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

PROJECT, REGION = "gc-job-intel", "us-central1"
ENDPOINT_ID, MODE, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
FEATURES = ["description_length", "company_other_postings", "company_stale_rate_loo", "experience_level",
            "work_type", "application_type", "is_remote", "has_salary", "is_senior_title"]


def clean(v):
    if isinstance(v, str) and v.lower() in ("true", "false"):
        return v.lower() == "true"
    return v


def skew(inst):
    """Push features well away from the training distribution."""
    out = dict(inst)
    if out.get("description_length") is not None:
        out["description_length"] = float(out["description_length"]) * 6
    if out.get("company_other_postings") is not None:
        out["company_other_postings"] = float(out["company_other_postings"]) * 10 + 50
    out["company_stale_rate_loo"] = min(1.0, float(out.get("company_stale_rate_loo") or 0) + 0.6)
    out["is_remote"] = True
    out["work_type"] = "Other"
    return out


def main():
    sql = (f"SELECT {', '.join(FEATURES)} FROM `{PROJECT}.jobs_curated.ghost_training_split` "
           f"WHERE is_holdout ORDER BY FARM_FINGERPRINT(CAST(job_id AS STRING)) LIMIT 2000")
    out = subprocess.run(["bq", "query", "--use_legacy_sql=false", f"--location={REGION}", "--format=json",
                          "--max_rows=2000", sql], capture_output=True, text=True, check=True).stdout
    rows = [{k: clean(v) for k, v in r.items()} for r in json.loads(out[out.index("["):])]
    random.seed(7)
    insts = [random.choice(rows) for _ in range(N)]
    if MODE == "skewed":
        insts = [skew(i) for i in insts]
    tok = {"v": None, "t": 0.0}
    lock = threading.Lock()

    def token():
        """Access tokens last about an hour and gcloud may hand back one that is already old, so ask again every
        10 minutes (a single token fetched at the start expired part-way through a 3,000-request run)."""
        with lock:
            if tok["v"] is None or time.time() - tok["t"] > 600:
                tok["v"] = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True,
                                          check=True).stdout.strip()
                tok["t"] = time.time()
            return tok["v"]

    url = (f"https://{REGION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}"
           f"/endpoints/{ENDPOINT_ID}:predict")

    def send(inst):
        for attempt in (1, 2):                      # a 401 means the token went stale: get a new one and retry once
            req = urllib.request.Request(url, data=json.dumps({"instances": [inst]}).encode(), method="POST",
                                         headers={"Authorization": f"Bearer {token()}",
                                                  "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 1:
                    with lock:
                        tok["v"] = None
                    continue
                return str(e)[:60]
            except Exception as e:
                return str(e)[:60]

    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(send, insts))
    ok = sum(1 for r in results if r == 200)
    print(f"mode={MODE} sent={N} ok={ok} errors={N - ok} seconds={time.time() - t0:.0f}")
    if ok != N:
        print("first error:", next(r for r in results if r != 200))


if __name__ == "__main__":
    main()
