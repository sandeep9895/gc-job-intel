# gc-job-intel

[![ci](https://github.com/sandeep9895/gc-job-intel/actions/workflows/ci.yml/badge.svg)](https://github.com/sandeep9895/gc-job-intel/actions/workflows/ci.yml)

**What it is:** a job-market intelligence project on Google Cloud, built on 123,849 real LinkedIn job postings.  
**What it finds:** *ghost jobs*, postings that stay open long after hiring has stopped, scored by a model with a ROC AUC of 0.90.  
**What it adds:** Gemini pulls the skills out of each posting, and a prototype screens resumes with explainable scores and a bias check for [Get Connected AI](https://getconnectedai.com).  
**How it is built:** BigQuery, Pub/Sub, Dataflow and Airflow pipelines, with IAM governance, monitoring, Terraform, CI, and an evaluation harness for the LLM steps.

## Architecture

![Architecture of gc-job-intel: source, ingest and store, process, models and AI, serve and use, plus governance and delivery lanes](docs/architecture.svg)

## Highlights

| Area | Result |
| --- | --- |
| Ghost-job model | BigQuery ML logistic regression with class weights and leak-free features, **ROC AUC 0.90**. The riskiest ~3% of postings hold ~58% of stale listings. |
| Posting age | Apply rate falls from 19.8% (same day) to 6.2% (8–30 days open). |
| Streaming | Pub/Sub → BigQuery subscription → real-time scoring view, plus a Dataflow job. |
| Gemini skill extraction | Runs entirely in BigQuery SQL. 0 API errors, 0 parse failures; 201 hard and domain skills across 20 postings vs. 66 from a regex dictionary. |
| Explainable fit scoring | Anchored 1–10 rubric with a bias guard. Right-role postings averaged 4.6 vs. 1.7 for wrong roles (2.7x). |
| Name redaction | On 5 fictional resumes (answer key: 9 names, 17 must-keep terms), Gemini caught 9 of 9 names and wrongly flagged 0; the Natural Language API caught 8 of 9 and wrongly flagged 2; Cloud DLP (default sensitivity) caught 9 of 9 and wrongly flagged 4 (Jenkins, Johnson & Johnson, Django, Julia). See `pipeline/11-governance/`. |
| Orchestration | Airflow DAG on Cloud Composer 3 (6 tasks, retries, data-quality gates). Backfill of 3 dates ran 18/18 tasks with 0 failures, and its daily snapshots matched the scheduled query on 12 of 12 rows. Environment deleted after testing. See `pipeline/07-composer/`. |
| Streaming (Beam on Dataflow) | 5-minute windowed per-company counts with allowed lateness and a dead-letter table. Counts matched a batch recount in 2 of 2 runs, and a late-data run updated a window 4, then 5, then 6 as late records arrived. Malformed and too-old records are kept, not dropped. See `pipeline/08-dataflow-beam/`. |
| Serving layer (Bigtable) | 123,849 ghost-job risk scores with top-3 feature attributions served by `company#job_id` row key. Single-row read p50 40.7 ms / p99 43.9 ms from Cloud Shell (network included) vs. 552 ms p50 for the same lookup in BigQuery. Instance deleted after testing. See `pipeline/09-bigtable/`. |
| Visual ELT (Data Fusion) | GCS CSV → Wrangler (5 directives) → BigQuery staging. 123,849 rows in, 1,719 blank-company rows dropped, 122,130 loaded; row count and distinct job_id matched a SQL recount exactly, with salary as FLOAT64 and timestamps as TIMESTAMP. Five failed runs first (IAM, then a stale sink schema), documented with fixes. Instance deleted after testing. See `pipeline/10-data-fusion/`. |
| Governance (IAM, policy tags, data-quality gate), done with limits | Default Compute Engine account lost `roles/editor`; 4 per-stage service accounts added and `composer-runner` narrowed from project-wide to 2 datasets; 0 user-managed keys. Tested by acting as each account: 4 expected accesses allowed and 7 expected refusals refused. A `pii_text` policy tag on 4 columns in 3 tables refused a normal read account, including on `SELECT *`, while untagged columns stayed readable. A daily scheduled data-quality gate (6 checks, run as a read-mostly service account) passed on 123,849 rows; a deliberate failure on a test copy (1,177 blanked IDs) failed the run and produced an alert email. BigQuery's own failure email did not reach the owner, so the alert is a Cloud Monitoring log policy. Limits: pipelines were not re-run under the new accounts, tags do not cover untagged copies, the real gate has not itself failed under the alert, and there is no freshness check. See `pipeline/11-governance/`. |
| Vertex AI (custom training, endpoint, monitoring) | Ghost-job model retrained as a Vertex custom job in its own container and served from an endpoint. On one fixed 24,677-row holdout, AUC 0.9095 vs. 0.9028 for BigQuery ML logistic regression (within noise); trees reach 0.9498 vs. 0.9426 for BigQuery ML boosted trees, so the gain came from the model type, not the platform. Endpoint median 295 ms per posting; its output matched the saved model on 200 postings (largest difference 4.4e-16). Vertex bill for the whole module $0.48 (nodes $0.29, monitoring $0.19, training $0.00) vs. $0.00 for BigQuery ML; an always-on node would be about $79 a month. Vertex Model Monitoring's own skew alert was never observed in two attempts. A BigQuery skew check on the logged requests flagged all 5 distorted features in the skewed batches and none in the normal batch. Resources deleted after testing. See `pipeline/12-vertex-custom/`. |
| GenAI evaluation (fit scoring, bias check, mini RAG) | 30 fictional resume-and-job pairs written by Claude and labelled blind by Sunny before any model run. The Gemini scorer matched Sunny on 21 of 30 pairs in run 1 and 22 of 30 in run 2 (70% and 73%); two humans matched each other on 23 of 30 (77%). Strict misses (strong vs. weak): 3 of 30. 29 of 30 pairs landed in the same band in both runs. A name-swap and employment-gap test on 5 pairs (20 comparisons) changed no score. Mini RAG over a 200-posting sample (15 per role family plus 50 distractors): 36 of 50 top-5 results relevant (72%) and 9 of 10 queries with at least one relevant result by Sunny's judgments; 90% and 10 of 10 by Claude's. Limits: fictional pairs, small sample, one prompt and model, retrieval only. See `pipeline/13-genai-eval/`. |
| Pandas cleaning and reproduction | Notebook cleans all 123,849 raw postings (dates, salaries, duplicates, locations, posting-age features) and reproduces BigQuery curated-layer numbers: 41 of 41 aggregates match, including the apply-rate-by-age table (19.8% same day down to 6.2% at 8 to 30 days). Findings: 0 repeated job IDs, 4,674 near-duplicates flagged, 70.9% of postings have no salary and none could be recovered from other columns. See `pipeline/14-pandas-cleaning/`. |
| Monitoring, alerting and cost | Two new scheduled checks run as a least-privilege service account and use `ASSERT`, so a failed check fails the run and the existing Cloud Monitoring log alert emails: a daily freshness check (today's snapshot exists) and a Monday model check (both models' AUC at least 0.85; measured 0.9426 boosted trees, 0.9028 logistic on 24,677 holdout rows). Both failure tests were simulated with throwaway copies: each run failed within seconds, the alert opened about 2 minutes later, and the email arrived within 4 to 10 minutes; a second failure re-notified on the same open alert. A 4-panel Looker Studio dashboard is live (run status, snapshot rows, model AUC, daily cost by service). Billing export is enabled, but it had only backfilled to 2026-11-01 when checked, so the cost panel shows one $0.00 point and the monthly cost report is interim. Limits: the snapshot reads a static table so rows processed is flat, AUC history has one point per model, and an email is a notification, not a page. See `pipeline/15-observability/`. |

The GenAI test sets are small (20 postings, 5 fictional resumes), so treat those numbers as prototype evidence, not benchmarks.

## Architecture, text version

<details>
<summary><b>Show the text version of the architecture</b> (the same pipeline in more detail)</summary>


```
Kaggle CSVs ──► Cloud Storage lake ──► BigQuery jobs_raw ──► jobs_curated ──► BigQuery ML ghost-job models
                      │                                          │                     │
                      │ Data Fusion (ELT, tested)                │                     │
                      │ Pandas notebook (reproduces curated)     │                     │
                                                                 │                     │
                    Pub/Sub ──► stream table ──► stream_scored view ◄──────────────────┘
                    Dataflow (Beam): windowed counts, dead-letter table
                                                                 │
         Nightly snapshot: scheduled query, or Composer DAG ──► daily_risk_snapshot ──► Bigtable serving layer
         Dataproc Serverless (PySpark) ──► skill co-occurrence
         Gemini + NL API remote models ──► skills, fit scores, redaction; mini RAG with embeddings
         Vertex custom training + endpoint (tested, then deleted) ──► compared with BigQuery ML

Governance:    per-stage service accounts, policy tags, daily data-quality gate
Observability: ops-checker service account ──► freshness check (daily) and AUC check (Mondays), both using ASSERT
               failed run ──► Cloud Monitoring log alert ──► email
               jobs_ops views + billing_export cost view ──► Looker Studio "gc-job-intel operations" dashboard
Delivery:      infra/terraform (existing resources, reviewed by plan only, never applied) · GitHub Actions ci (lint, mocked
               tests, terraform validate, docker build) · demo/ FastAPI screening service (Cloud Run, private) · eval/ harness
```

The diagram shows what was built across the modules. Billable resources (for example Data Fusion, Vertex endpoint, Composer) were deleted after testing; each module's README says what was left running.

</details>

## Repository layout

| Path | What's in it |
| --- | --- |
| `pipeline/01-setup` | Project, APIs, lake bucket, datasets, raw load (Cloud Shell) |
| `pipeline/02-warehouse-and-model` | Curated layer, company features, ghost-job training, evaluation, scoring, dashboard table (queries 01–13) |
| `pipeline/03a-skills-nl-api` | First skill-extraction attempt with the Natural Language API |
| `pipeline/03b-skills-dictionary` | 39-skill SQL dictionary and skill analysis (queries 14–17) |
| `pipeline/04-streaming` | Pub/Sub, BigQuery subscription, job-board simulator, Dataflow, real-time scoring view |
| `pipeline/05-scheduled-pipeline` | Idempotent nightly snapshot (delete-then-insert) and backfill |
| `pipeline/06-spark-dataproc` | PySpark skill co-occurrence on Dataproc Serverless |
| `pipeline/07-composer` | Airflow DAG on Cloud Composer 3 for the nightly snapshot, with backfill and snapshot comparison |
| `pipeline/08-dataflow-beam` | Beam pipeline on Dataflow: windowed counts, allowed lateness, dead-letter table |
| `pipeline/09-bigtable` | Bigtable serving layer, loader and latency comparison with BigQuery |
| `pipeline/10-data-fusion` | Cloud Data Fusion ELT pipeline (GCS to Wrangler to BigQuery), exported JSON and results |
| `pipeline/11-governance` | Per-stage service accounts, role matrix, policy tags and test results |
| `pipeline/12-vertex-custom` | Vertex custom training container, endpoint, monitoring attempts, BigQuery skew check and BigQuery ML vs. custom comparison |
| `pipeline/13-genai-eval` | 30-pair fit-scoring evaluation with blind labels, bias check, mini RAG and a bank-evaluation checklist |
| `pipeline/14-pandas-cleaning` | Pandas cleaning notebook on the raw postings and a row-by-row diff against BigQuery |
| `pipeline/15-observability` | Freshness and AUC checks, failure tests, ops views, billing cost view, interim cost report |
| `infra/terraform` | Terraform for the datasets, lake bucket, topic, service accounts and IAM that exist today, with an inventory. Plan only, never applied |
| `demo/` | FastAPI skill-extraction and explainable-screening demo on synthetic data, Dockerfile and a gated Cloud Run deploy script. Deployed to Cloud Run on 2026-12-29, private (IAM only) |
| `eval/` | Evaluation harness, 30-pair golden set, pricing and and real Gemini results for prompts v1 and v2 in `results/` |
| `tests/` | Unit tests for the resume agent, the demo and the harness; Gemini is always mocked |
| `genai-builds/` | Gemini and NL API remote models; Builds 1–3 SQL; Build 4 AutoML vs. BigQuery ML write-up |
| `docs/` | Full learning report and study notes |

## Infrastructure (Terraform)

`infra/terraform/` describes what already exists in the project: six BigQuery datasets, the `gc-job-intel-lake` bucket, the `new-postings`
topic, seven service accounts and ten additive IAM bindings, and the private Cloud Run demo (its three APIs, image repository, writer grant and
service), adopted with import blocks. It was reviewed with `terraform plan` in Cloud Shell (Terraform 1.17.3): **31 to import, 0 to add,
0 to change, 0 to destroy**. The Cloud Run service needed its Google-set defaults written into the file before the plan was clean.
`terraform apply` has not been run. Tables, scheduled
queries and the buckets created by Dataflow, Dataproc and Vertex AI are out of scope; `INVENTORY.md` lists what exists, what was deleted and why.

## CI and tests

`.github/workflows/ci.yml` runs on every pull request and push to `main`: ruff (bugs only), the unit tests, `terraform fmt -check` and
`validate`, and a Docker build that starts the demo and calls `/health`. It uses no cloud credentials and makes no Gemini calls; tests fail
if anything tries to reach a non-local address. The two live-Gemini workflows (`agent-eval`, `help-desk-eval`) are separate and unchanged.

## Live demo

`demo/` is a small FastAPI service (`/health`, `/extract-skills`, `/screen`) that reuses the resume agent's redaction and band rule, with
versioned prompts and a swappable model provider. Its Trust Score breakdown is **illustrative** and is not how Get Connected computes its
score. **It is deployed to Cloud Run as a private service** (IAM only, no public link, scales to zero), by running `demo/deploy.sh` by hand
after an approved dry run; there is no automatic deploy pipeline. On 2026-12-29 an authenticated call to `/health` returned ok, a call without
credentials returned 403, and `/screen` on the invented sample resume returned a strong fit with the name, email, phone and location redacted.
The container also builds and answers `/health` in CI. The runtime account (`demo-runner`, Vertex AI User only) and the other cloud changes
were made with `gcloud`, not Terraform; `infra/terraform/README.md` lists them.

## LLM evaluation

`eval/` runs the demo over 30 fictional resume and job pairs and compares prompt versions. The reference labels are Sunny's blind
labels from Module 7. The expected skills per resume were drafted by Claude and reviewed by Sunny on 2026-12-27 (25 of 30 lists confirmed,
3 changed, 2 left as drafted); the runs below use the reviewed lists. The match is strict text match, so the skill numbers are indicative.
Model `gemini-3.8-flash`, one attempt per call, run on 2026-12-27 and 2026-12-28.

| Metric | Prompt v1 | Prompt v2 |
| --- | --- | --- |
| Skill precision / recall / F1 | 0.707 / 0.832 / 0.764 | 0.778 / 0.867 / 0.820 |
| JSON valid on first try | 60 of 60 calls | 60 of 60 calls |
| Fit band, exact match with Sunny | 15 of 30 | 16 of 30 |
| Fit band, within one band | 25 of 30 | 26 of 30 |
| Strong vs weak (opposite) | 5 | 4 |
| Spearman, score vs label | 0.626 | 0.627 |
| Latency per pair p50 / p95 | 10.0 s / 39.5 s | 9.3 s / 19.3 s |
| Cost per run (30 pairs, 60 calls) | $0.044 | $0.049 |

What this does and does not show: with 30 pairs, the one-pair difference in fit agreement is noise. v2 scored higher on skills in every run
(F1 gap 0.03 to 0.06), but the same prompt on the same data moved by up to 0.03 between runs, and part of the gain is phrasing (v2 returns
shorter skill names that match the list more often). Fit bands and confusion matrices were identical in all three runs of each prompt. Neither prompt fixed the four pairs Sunny labelled
strong or weak that the model put on the other side (title versus duties, a keyword-heavy junior, a missing ICU requirement), and
both almost never return "partial" (1 of 30) where Sunny gave 11, because the demo's band rule is deterministic. Full tables, the
per-pair files, the confusion matrices and the earlier repeat runs are in `eval/results/`; method and caveats are in `eval/README.md`.

## How to run

1. Create a Google Cloud project and set `PROJECT_NUMBER` where scripts reference it.
2. Download the [LinkedIn Job Postings 2023–2024](https://www.kaggle.com/datasets/arshkon/linkedin-job-postings) dataset from Kaggle. The data isn't included in this repo.
3. Run `pipeline/01-setup/setup.sh` in Cloud Shell, then the SQL files in each folder in numeric order in the BigQuery editor.
4. For the GenAI builds, run `genai-builds/00_setup_gemini_connection.sh`, then `01_remote_models.sql`, then the build files.

Files ending in `.sh` run in Cloud Shell; `.sql` files run in the BigQuery editor. Small Gemini and NL API runs cost cents or fit in the free tier, but check current pricing first. Don't train AutoML in your own project; tabular training bills per node-hour.

## Docs

- [Learning report](docs/learning-report.md): every step, finding, gotcha and command for the pipeline
- [Intro to AI & ML on Google Cloud study guide](docs/intro-ai-ml-google-cloud-study-guide.md): course notes, lab log and the Build 1–4 log
- [GCP Data Engineering study guide](docs/gcp-data-engineering-study-guide.md): notes for the four-course specialization
- [Kaggle SQL notes](docs/kaggle-sql-notes.md): Intro to SQL and Advanced SQL exercises in BigQuery SQL

Course notes are my own summaries written from public syllabus pages, not copies of course material.
