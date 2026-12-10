"""Load ghost-job risk scores and top-3 feature attributions into Bigtable.

Source: ML.EXPLAIN_PREDICT on ghost_model_v1 over ghost_training (same inputs as posting_scores).
Row: key = company#job_id, column family `risk`: stale_score, risk_tier, top_features.
Also writes sample_keys.json (1,000 random existing keys) for the latency benchmark.
"""
import json, random
from google.cloud import bigquery, bigtable
from rowkey import make_key

PROJECT, INSTANCE, TABLE = "gc-job-intel", "gc-job-intel-bt", "ghost_scores"

SQL = """
SELECT job_id, company_name,
       ROUND(probability, 4) AS stale_score,
       CASE WHEN probability >= 0.99 THEN '1. High'
            WHEN probability >= 0.74 THEN '2. Medium' ELSE '3. Low' END AS risk_tier,
       ARRAY(SELECT AS STRUCT feature, ROUND(attribution, 4) AS attribution
             FROM UNNEST(top_feature_attributions) ORDER BY ABS(attribution) DESC LIMIT 3) AS top3
FROM ML.EXPLAIN_PREDICT(
  MODEL `gc-job-intel.jobs_curated.ghost_model_v1`,
  (SELECT * FROM `gc-job-intel.jobs_curated.ghost_training`),
  STRUCT(3 AS top_k_features, 0.5 AS threshold))
"""

bq = bigquery.Client(project=PROJECT)
table = bigtable.Client(project=PROJECT).instance(INSTANCE).table(TABLE)

rows, batch, keys, n = bq.query(SQL).result(), [], [], 0
for r in rows:
    key = make_key(r["company_name"], r["job_id"])
    row = table.direct_row(key)
    row.set_cell("risk", b"stale_score", str(r["stale_score"]).encode())
    row.set_cell("risk", b"risk_tier", r["risk_tier"].encode())
    row.set_cell("risk", b"top_features",
                 json.dumps([[f["feature"], f["attribution"]] for f in r["top3"]]).encode())
    batch.append(row); keys.append([r["company_name"], r["job_id"]])
    if len(batch) == 500:
        statuses = table.mutate_rows(batch)
        bad = [s for s in statuses if s.code != 0]
        assert not bad, f"{len(bad)} failed mutations, first: {bad[0].message}"
        n += len(batch); batch = []
        if n % 20000 == 0:
            print("loaded", n)
if batch:
    statuses = table.mutate_rows(batch)
    assert all(s.code == 0 for s in statuses)
    n += len(batch)
random.seed(7)
json.dump(random.sample(keys, 1000), open("sample_keys.json", "w"))
print("loaded rows:", n, "- wrote sample_keys.json (1000 keys)")
