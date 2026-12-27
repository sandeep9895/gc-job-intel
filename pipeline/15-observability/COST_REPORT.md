# What gc-job-intel costs (measured through 2026-12-21)

**Status: three days measured (2026-12-19 to 2026-12-21), not yet a full month.** A per-month figure needs the billing export
(turned on 2026-12-20) and a full month of use. Numbers below are measured unless marked "judgment".

## Measured: Module 9 cost
Cloud Billing, Reports, grouped by service, charge period December 19-21, 2026: **total $0.04** (usage $0.07 minus $0.03 shown
as "Other savings" on Vertex AI). Module 9's cap was $0.50. Nearly all of it is the Module 7 and 8 evaluation work on 2026-12-19,
not Module 9 itself.

| Service | Usage cost | Other savings | Subtotal |
|---|---|---|---|
| Vertex AI | $0.07 | -$0.03 | $0.04 |
| Gemini API | $0.00 | $0.00 | $0.00 |
| Cloud Storage | $0.00 | $0.00 | $0.00 |

By day: 2026-12-19 was the only day with a visible cost; 2026-12-20 shows nothing; 2026-12-21 shows a very small Gemini API amount that
rounds to $0.00. I did not drill into what produced the 2026-12-21 Gemini API usage. The scheduled checks, dashboard and billing
export left running therefore did not show a visible charge over these three days (not itemized per query).

## Measured: 2026-12-19, by service (Cloud Billing, Reports, grouped by SKU)
That day ran Module 7 (fit scoring and a mini RAG) and Module 8 (Pandas cleaning).

| Service | What it was | Usage cost |
|---|---|---|
| Vertex AI | Gemini 3.8 Flash text output, batch predictions (10,675 count) | $0.04 |
| Vertex AI | Gemini 3.8 Flash text input (20,918 count) | $0.02 |
| Vertex AI | Text embedding (460,037 count) | $0.01 |
| BigQuery | Active logical storage (0.05 GiB-month) | $0.00 |
| Cloud Storage | A few operations, 0.48 GiB inter-region transfer (the Module 8 file copy) | $0.00 |

The usage lines add to $0.07. The report's subtotal and total are **$0.04**; the $0.03 difference is shown as "Other savings" on
Vertex AI. The page does not say what the savings are, so I do not know whether they are a credit or a free-tier allowance.

## What is always on (not one-off)
- Nightly snapshot, freshness check, weekly AUC check, data-quality gate: scheduled BigQuery queries over small tables. Not yet
  measured separately; their bytes billed are visible in the `jobs_ops.v_scheduled_query_runs` view.
- BigQuery and Cloud Storage storage of the project's tables and the raw file: 0.05 GiB-month in BigQuery on the measured day.
- Billing export, dashboard (Looker Studio is free), and the existing log alert: not measured yet. Cloud Monitoring lists a charge
  per alert condition; whether this log-based alert incurs it is **not verified**.

## What to expect per month (judgment, not measured)
The one-off evaluation work (Gemini and embeddings) is the only line that was above a cent on the measured day, and it only recurs if
the evaluation is re-run. The always-on pieces are expected to be cents per month; this report will be updated with the real figure
once a month of export data exists.

## Top optimization (judgment, based on the measured ranking)
Model output tokens were the most expensive line on the measured day, ahead of input and embeddings. The cheapest saving is to cap
the length of each model reply (a short reason is enough for scoring) and to re-run the evaluation only on the changed pairs instead
of all 30 each time. Second: keep the budget alert in place, as the biggest cost risk is an accidental large model run, not the
scheduled queries.

## What would make this report final
1. Done 2026-12-20: billing export table present and `billing_export.v_daily_cost_by_service` created (2 rows so far, both $0.00 on 2026-11-01; December not backfilled).
2. Done 2026-12-20: dashboard panel 4 (daily cost by service) connected to that view.
3. Done 2026-12-27: Billing report for 2026-12-19 to 2026-12-21 recorded above.
4. Waiting: the export backfill reaching December, and a full month of use. Replace "judgment" lines with a measured month of figures.
