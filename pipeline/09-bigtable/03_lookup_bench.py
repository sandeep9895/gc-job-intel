"""Lookup + latency benchmark. Run from Cloud Shell (client-side latency, includes network).

  python 03_lookup_bench.py one COMPANY JOB_ID    # one lookup, prints score + top features
  python 03_lookup_bench.py bench                 # 1,000 single-row reads, p50/p95/p99
  python 03_lookup_bench.py bq                    # 20 BigQuery lookups of the same kind, for comparison
  python 03_lookup_bench.py count                 # rows in Bigtable vs rows in the source BigQuery table
"""
import json, statistics, sys, time
from google.cloud import bigtable
from rowkey import make_key, company_range

PROJECT, INSTANCE, TABLE = "gc-job-intel", "gc-job-intel-bt", "ghost_scores"
table = bigtable.Client(project=PROJECT).instance(INSTANCE).table(TABLE)


def lookup(company, job_id):
    row = table.read_row(make_key(company, job_id))
    if row is None:
        return None
    c = row.cells["risk"]
    return {"stale_score": float(c[b"stale_score"][0].value), "risk_tier": c[b"risk_tier"][0].value.decode(),
            "top_features": json.loads(c[b"top_features"][0].value)}


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * len(xs) + 0.5)) - 1)]


mode = sys.argv[1]
if mode == "one":
    print(lookup(sys.argv[2], int(sys.argv[3])))
elif mode == "bench":
    keys = json.load(open("sample_keys.json"))
    ms = []
    for company, job_id in keys:
        t = time.perf_counter()
        assert lookup(company, job_id) is not None
        ms.append((time.perf_counter() - t) * 1000)
    print(f"reads={len(ms)} first_read={ms[0]:.1f}ms  all: min={min(ms):.1f} p50={pct(ms,50):.1f} "
          f"p95={pct(ms,95):.1f} p99={pct(ms,99):.1f} max={max(ms):.1f} ms")
    warm = ms[50:]
    print(f"excluding first 50 (warm-up): p50={pct(warm,50):.1f} p95={pct(warm,95):.1f} p99={pct(warm,99):.1f} ms")
    biggest = max({k[0] for k in keys[:200]}, key=lambda c: sum(1 for k in keys if k[0] == c))
    s, e = company_range(biggest)
    t = time.perf_counter()
    n = sum(1 for _ in table.read_rows(start_key=s, end_key=e))
    print(f"range read: {n} rows for company '{biggest}' in {(time.perf_counter()-t)*1000:.1f} ms")
elif mode == "count":
    from google.cloud.bigtable import row_filters
    n = sum(1 for _ in table.read_rows(filter_=row_filters.StripValueTransformerFilter(True)))
    from google.cloud import bigquery
    src = list(bigquery.Client(project=PROJECT).query(
        "SELECT COUNT(*) c, COUNT(DISTINCT CONCAT(IFNULL(TRIM(company_name),'(unknown)'),'#',CAST(job_id AS STRING))) k "
        "FROM `gc-job-intel.jobs_curated.ghost_training`").result())[0]
    print(f"bigtable_rows={n} source_rows={src.c} source_distinct_keys={src.k}")
elif mode == "bq":
    from google.cloud import bigquery
    bq, keys, ms = bigquery.Client(project=PROJECT), json.load(open("sample_keys.json")), []
    for company, job_id in keys[:20]:
        t = time.perf_counter()
        list(bq.query(f"SELECT stale_score, risk_tier FROM `gc-job-intel.jobs_curated.posting_scores` "
                      f"WHERE job_id = {int(job_id)}").result())
        ms.append((time.perf_counter() - t) * 1000)
    print(f"BigQuery lookups={len(ms)} p50={pct(ms,50):.0f} p95={pct(ms,95):.0f} max={max(ms):.0f} ms")
