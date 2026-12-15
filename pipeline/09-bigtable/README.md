# 09 - Bigtable serving layer

Status: **run on a real Bigtable instance (1 node, us-central1-b), measured, and deleted afterwards.**

Goal: millisecond point lookups of a posting's ghost-job risk score and top features, the serving
job BigQuery is not built for.

| File | Purpose |
| --- | --- |
| `rowkey.py` (+ `test_rowkey.py`) | Row-key design and range helper (3 unit tests) |
| `01_create_instance.sh` | 1-node instance and table (bills hourly) |
| `02_load.py` | Score every posting with `ML.EXPLAIN_PREDICT`, write score + tier + top 3 features |
| `03_lookup_bench.py` | One lookup, 1,000-read latency benchmark, range read, BigQuery comparison, row count |
| `04_delete_instance.sh` | Delete the instance |

## Row key

`company_name#job_id` (job_id zero-padded to 12 digits). The repo has no `company_id` column, so the
company name is the prefix.

- A point read needs both company and job id. A lookup by job id alone cannot use the key and would need a scan.
- All postings of one company are adjacent, so "everything for company X" is one range read.
- No timestamp or sequential counter in the key, so no reverse-timestamp trick and no write hotspot from a growing key.
- Postings with no company name are stored under `(unknown)`. That one prefix holds 1,719 rows, the largest
  group, so it is the first hotspot candidate under real traffic. Salting or splitting it would be the fix.
  Salting spreads load but turns a company range read into a fan-out, so it was not used at this size.

## Measured results (2026-12-10)

| Check | Result |
| --- | --- |
| Rows loaded | 123,849 in Bigtable = 123,849 source rows = 123,849 distinct keys |
| One lookup | Score 0.6746, tier `3. Low`, top features description_length (+0.3653), company_stale_rate_loo (-0.2916), is_remote (-0.2034) |
| 1,000 single-row reads | p50 40.7 ms, p95 42.2 ms, p99 43.9 ms, min 36.5 ms; first read 245 ms (connection setup) |
| Excluding first 50 reads | p50 40.7 ms, p95 42.2 ms, p99 43.9 ms |
| Range read, `(unknown)` prefix | 1,719 rows in 1,401 ms |
| BigQuery equivalent lookup (20 queries) | p50 552 ms, p95 982 ms, max 982 ms |

Bigtable's median was about 14x faster than BigQuery's for the same lookup.

## Limits

- Latency was measured sequentially from Cloud Shell, so it includes the network. The very tight spread
  suggests a fixed round trip dominates; Bigtable's own server time was not measured and no in-region
  figure is claimed.
- The BigQuery comparison has 20 samples: enough for the order of magnitude, not for tail latency.
- The loader's scores come from `ML.EXPLAIN_PREDICT`, not the stored `posting_scores` table. They were not
  cross-checked row by row against it.
- The Bigtable client printed Cloud Monitoring metrics-exporter errors during the run (a background
  client metrics write, unrelated to the data). The load was confirmed by the row count.
- Cost, from the Billing report for 2026-12-04 to 2026-12-15: Cloud Bigtable $0.00. The instance existed for about
  6 minutes. I earlier wrote that a node bills about $0.65 an hour with a one-hour minimum; $0.00 does not fit a
  one-hour minimum and I did not verify the claim, so it is removed.
