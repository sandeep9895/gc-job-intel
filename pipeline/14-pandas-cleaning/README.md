# Module 8: cleaning the raw postings with Pandas

Status: **closed 2026-12-19; built and run on the real file** (Cloud Shell, pandas 3.1.2, numpy 2.4.6). The run copied one 517 MB file inside Google's network and ran one small read-only BigQuery query, and created no cloud resource. Cost: see below.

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

## Results (123,849 raw postings)

**Diff against BigQuery: 41 of 41 aggregates match, 0 differences.** Compared: raw and curated row counts (123,849 both),
distinct companies, reposted rows, sum and average of `days_open`, remote rows, rows by work type and by experience level,
first and last listed date, salary rows and average salary, and the apply-rate-by-age table. A match shows the Pandas
version applies the same rules as the SQL; it does not show the rules are right.

Apply rate by posting age, reproduced from Pandas (matches `03_apply_rate_by_age.sql`):

| Posting age | Postings with applies | Apply rate |
|---|---|---|
| Same day | 22,311 | 19.8% |
| 1 to 7 days | 660 | 10.4% |
| 8 to 30 days | 327 | 6.2% |
| 30+ days | 21 | 7.2% |

What the cleaning found:
- **Missing values:** `closed_time` 99.1%, `med_salary` 94.9%, `remote_allowed` 87.7%, `applies` 81.2%, `min_salary` and
  `max_salary` 75.9%, `pay_period` and `normalized_salary` 70.9%, experience level 23.7%, `views` and `company_name` 1.4%.
- **Duplicates:** no repeated `job_id`, so keeping the latest row per `job_id` removed 0 rows (BigQuery's equivalent step also
  removed none). 4,674 near-duplicates (different `job_id`, same company, title, location and description text; 3.8%) are
  flagged, not removed.
- **Salaries:** 36,073 postings (29.1%) have a salary; 87,776 (70.9%) do not. The planned "derive a yearly figure from min, median
  or max and the pay period" rule added **0 rows**: wherever a pay period exists, `normalized_salary` already exists. Missing
  salaries cannot be recovered from the other columns in this file, so they stay missing. Nothing was averaged in.
- **Locations:** 105,088 "City, ST" (parsed to city and state), 8,125 country-only, 5,125 metro areas, 3,896 state-level,
  1,615 left as other (1.3%; for example "Greater Houston" and "Los Angeles, California, United States"). Distinct location
  strings stayed 8,526 before and after, so the raw values were already consistent and nothing merged; the step added structure,
  not de-duplication. A first version left 10,636 rows as other; adding state-level and metro-area classes brought it to 1,615.
- **Posting age:** 113,185 same day (91.4%), 8,442 at 1 to 7 days (6.8%), 2,192 at 8 to 30 days (1.8%), 30 at over 30 days.
  `days_open` averages 0.5 and peaks at 135; days to expiry ranges from 3 to 180.

## Not done
- Cleaned data is not written anywhere; this module only reproduces and checks the curated layer.
- Remaining 1,615 location strings are not classified; near-duplicates are flagged but their effect on the ghost-job model is not tested.

## Cost
Checked in Cloud Billing, Reports, grouped by SKU, for 2026-12-19 on 2026-12-20: **$0.00 at the report's precision (under one cent).**
The one visible trace of this module is 0.48 GiB of inter-region network transfer (the 516,843,769-byte copy of the raw file, which is
0.48 GiB), billed at $0.00, plus a handful of Cloud Storage operations, also $0.00. Cloud Shell itself is free.
