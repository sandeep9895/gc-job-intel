# Module 8: cleaning the raw postings with Pandas

Status: **in progress (started 2026-12-19).** The notebook has been run end-to-end on synthetic data to check the code,
but **not yet on the real postings file**, so there are no real results below yet.

## Goal
Show Pandas and NumPy work on the project's own data: clean the raw LinkedIn postings CSV in a notebook, then reproduce one
BigQuery curated-layer result in Pandas and diff the two.

## What the notebook does (`clean_postings.ipynb`, source `clean_postings.py`)
1. Load the raw CSV and profile missing values per column.
2. Parse the epoch-millisecond time columns into UTC timestamps.
3. Strip text fields, build the remote flag, remove repeated `job_id` rows (keep the latest listing, the same rule as the
   curated SQL) and flag near-duplicates (different `job_id`, same company, title, location and description text).
4. Missing salaries: keep `normalized_salary` where given; otherwise derive a yearly figure from min, median or max and the
   pay period; otherwise leave it missing. Each row gets a `salary_source`. No averages are filled in.
5. Normalize locations: "City, ST" with a validated state code; country-only and other values flagged, not guessed.
6. Posting-age features: `days_open`, `is_reposted`, `days_to_expiry`, an age bucket, day of week, month.
7. Reproduce the curated-layer numbers (`bq_reference.sql` is the BigQuery side) and the apply-rate-by-age table.
8. Diff row by row; write `out/diff.csv`.

## How to run (Cloud Shell)
`bash run_in_cloud_shell.sh` after uploading `clean_postings.ipynb`, `clean_postings.py`, `bq_reference.sql` and the script.
It copies the raw CSV from the lake bucket, runs the reference query into `bq_aggregates.csv`, executes the notebook and prints
the diff. Nothing is written back to BigQuery or the bucket.

## Results
Pending the first run on the real file.

## Not done
Pending.
