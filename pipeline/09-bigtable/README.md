# 09 - Bigtable serving layer

Status: **code written, row-key logic unit-tested locally. Not yet run against Bigtable.**

Goal: millisecond point lookups of a posting's ghost-job risk score and top features, the serving
job BigQuery is not built for.

| File | Purpose |
| --- | --- |
| `rowkey.py` (+ `test_rowkey.py`) | Row-key design and range helper |
| `01_create_instance.sh` | 1-node instance and table (bills hourly) |
| `02_load.py` | Score every posting with `ML.EXPLAIN_PREDICT`, write score + tier + top 3 features |
| `03_lookup_bench.py` | One lookup, 1,000-read latency benchmark, range read, BigQuery comparison |
| `04_delete_instance.sh` | Delete the instance |

Row key: `company_name#job_id` (job_id zero-padded). The repo has no `company_id` column, so the
company name is the prefix. A point read needs both company and job id; all postings of one company
are adjacent, so "everything for company X" is one range read. Trade-off: a lookup by job_id alone
cannot use the key and would need a scan.

Results: not yet measured.
