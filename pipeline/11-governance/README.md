# 11 - Governance: least privilege and policy tags

Status: **Least privilege and policy tags done and verified on 2026-12-14; Cloud DLP comparison done on 2026-12-15. The scheduled data-quality gate is not done yet.**

The project started with one broad identity doing almost everything: the default Compute Engine
service account held `roles/editor`. This session gives each pipeline stage its own service account
with only the access it needs, removes `editor` from the default account, and tests the result by
acting as each account.

Placeholders: `<PROJECT_NUMBER>` is the numeric project number; `<OWNER>` is the project owner's
Google account.

## Audit before changing anything

Read-only commands, run in Cloud Shell:

- 3 user-created service accounts existed: the default Compute Engine account, `composer-runner`
  and `gh-eval`.
- `roles/editor` was held twice. One holder was the default Compute Engine account. The other was
  Google's own APIs service agent (`<PROJECT_NUMBER>@cloudservices...`), which I left alone.
- All 3 BigQuery datasets (`jobs_raw`, `jobs_curated`, `jobs_staging`) used the old default access:
  every project `editor` could write and every `viewer` could read. `jobs_staging` also listed the
  default Compute Engine account as an individual owner.
- User-managed keys on the three service accounts: **0**. No credential file can be copied out.

## Role matrix: before and after

| Account | Before | After |
| --- | --- | --- |
| Project owner (human) | `owner` | `owner`, plus Fine-Grained Reader on the `pii_text` policy tag (see below) |
| Default Compute Engine account | `editor`, `datafusion.runner`, `dataproc.worker`; owner of `jobs_staging` | `datafusion.runner`, `dataproc.worker` only. No dataset access. Cannot create BigQuery jobs. |
| `composer-runner` | `bigquery.dataEditor` (whole project), `bigquery.jobUser`, `composer.worker`; `objectViewer` on the lake bucket | `bigquery.jobUser`, `composer.worker`; `dataEditor` only on `jobs_curated` and `jobs_raw`; lake bucket access unchanged |
| `gh-eval` | `aiplatform.user` | Unchanged |
| `beam-runner` (new) | - | `dataflow.worker`, `bigquery.jobUser`; `dataEditor` on `jobs_raw`; `objectAdmin` on the Dataflow staging bucket |
| `datafusion-runner` (new) | - | `datafusion.runner`, `dataproc.worker`, `bigquery.jobUser`; `dataEditor` on `jobs_staging`. The Data Fusion service agent holds `serviceAccountUser` on it. |
| `dq-validator` (new) | - | `bigquery.jobUser`; `dataViewer` on all three datasets |
| `bigtable-reader` (new) | - | No grants yet. The Bigtable instance is deleted; the reader role will be bound to the instance when it is recreated. |
| Google-managed service agents | Various | Unchanged |

Why the Data Fusion agent grant matters: in Module 4 the first runs failed because the Data Fusion
service agent was not allowed to act as the account running the pipeline. The new account has that
grant from the start.

## Test results

Each test ran a query as the named account, using a short-lived token. The first attempt at these
tests was invalid: my account was not allowed to create tokens, the token variable came back empty,
and `bq` silently used my own login. Those results were discarded. I then granted my account Token
Creator on each service account, added a check that stops if the token is empty, and re-ran
everything. The temporary Token Creator grants were removed afterwards and the removal was checked.

| Test | Account | Action | Result |
| --- | --- | --- | --- |
| T1 | `beam-runner` | create table in `jobs_raw` | Allowed |
| T2 | `beam-runner` | create table in `jobs_curated` | Denied (`bigquery.tables.create`) |
| T3 | `beam-runner` | read `jobs_curated` metadata | Denied |
| T4 | `dq-validator` | read `jobs_curated` metadata | Allowed |
| T5 | `dq-validator` | create table in `jobs_raw` | Denied (`bigquery.tables.create`) |
| T6 | `composer-runner` | create table in `jobs_curated` | Allowed |
| T7 | `composer-runner` | create table in `jobs_raw` | Allowed |
| T8 | `composer-runner` | create table in `jobs_staging` | Denied (`bigquery.tables.create`) |
| T9-T11 | default Compute Engine account | create table in each of the 3 datasets | Denied: no `bigquery.jobs.create` permission in the project |

T9-T11 are refused earlier than a dataset-level check would: the account can no longer run any
BigQuery job. Test tables were cleaned up; a final listing found none left.

An unexpected finding: project owner is not enough to act as a service account. Creating a token
for another account needs `serviceAccountTokenCreator` on that account.

## Policy tags (column-level security)

A taxonomy `gc-job-intel-sensitivity` with one tag, `pii_text`, was created in `us-central1` (the
same location as the datasets) with fine-grained access control turned on. The tag was attached to:

| Table | Tagged columns |
| --- | --- |
| `jobs_raw.postings` | `description` |
| `jobs_curated.postings` | `description` |
| `jobs_curated.build3_resumes` | `resume_text`, `true_names` |

Each table's schema was backed up before the change. The Data Catalog API was enabled for this
(free).

| Test | Account | Action | Result |
| --- | --- | --- | --- |
| T12 | project owner, before any grant | read a tagged column | Not captured (scrolled off the screen) |
| T13 | `dq-validator` | count an untagged column in `jobs_curated.postings` | Allowed (122,130) |
| T14 | `dq-validator` | count `resume_text` | Denied, error names the `pii_text` tag and the column |
| T15 | `dq-validator` | `SELECT *` on `build3_resumes` | Denied, error lists both tagged columns |
| T16 | project owner, after granting itself Fine-Grained Reader on the tag | count `resume_text` | Allowed (5 rows) |

What this shows: an account with normal read access to a dataset is still refused on a tagged
column, including through `SELECT *`, and untagged columns in the same account stay readable. The
tests only counted values, so no tagged text was printed.

Limits to be clear about:

- **Tags do not follow copies.** `description` also exists, untagged, in `jobs_raw.postings_airflow`,
  `postings_dataflow` and `postings_stream`, and in `jobs_curated.postings_airflow`.
  `jobs_raw.postings.skills_desc` and `jobs_curated.build3_nl.nl_names` are untagged too. I tagged
  the main sources, not every copy.
- Granting the project owner Fine-Grained Reader is a deliberate exception: the DLP step needed to read
  descriptions. Remove it if it is no longer needed.
- The resumes in `build3_resumes` are fictional test data, so tagging them demonstrates the control; it
  does not protect real people's data.
- Tagging changes what `SELECT *` does on these tables for everyone without the reader role.
- Temporary Token Creator grants used for the tests were removed again; the removal was checked.

## Cloud DLP versus the Gemini redaction build

Method: `content.inspect` on the regional `us-central1` endpoint with the `PERSON_NAME` detector at
the default sensitivity (`POSSIBLE`, no tuning), scored with the same answer key and the same overlap
rule as `genai-builds/build3_name_redaction.sql`. The resumes are the 5 fictional Build 3 resumes.

| Tool | Names caught | Must-keep terms wrongly flagged | Which ones |
| --- | --- | --- | --- |
| Gemini | 9 of 9 | 0 of 17 | none |
| Natural Language API | 8 of 9 (missed Linda Park) | 2 of 17 | Jenkins, Julia |
| Cloud DLP | 9 of 9 | 4 of 17 | Jenkins, Johnson & Johnson, Django, Julia |

Correction found along the way: the Build 3 header and the main README said "of 16". The answer key
has 17 must-keep terms (3 + 3 + 3 + 4 + 4), and re-running the original scoring query reported 17 for
both tools. The Gemini and Natural Language API results themselves did not change. Every mention was
corrected.

A sample of 200 real posting descriptions (random 1 percent table sample of `jobs_curated.postings`),
counts only, no text printed:

| Type | Findings | Postings affected |
| --- | --- | --- |
| Person names | 233 | 78 of 200 |
| Email addresses | 12 | 11 of 200 |
| Phone numbers | 3 | 3 of 200 |

There is no answer key for real postings, so the name count is an upper bound: on the resume test the
same detector flagged tool and company names as people. The email and phone counts were not checked.

Cost: 855,913 bytes inspected in total. At the worst-case $3 per GB that is under $0.003.

What was measured: on the resume test set DLP matched Gemini on catching names and beat the Natural
Language API on the name it missed, but flagged 4 tools or companies as people where Gemini flagged
none.

What was not measured, so these are expectations, not results: DLP is a rule-and-pattern service, so I
would expect it to suit emails, phone numbers and ID formats, and it is priced per byte, repeatable and
part of the governance tooling (inspection jobs, de-identification, audit). A language model reads the
context around a word, which is what the tool-versus-person traps test. Not tried: tuning DLP's
sensitivity or adding exclusion rules, other info types, Gemini on the posting sample, or DLP accuracy
on real postings.

## What this does not prove

- **No pipeline was re-run under its new account.** Composer, Data Fusion and Bigtable are deleted;
  recreating them to re-test would cost money (Data Fusion alone about $1.80 an hour). They are
  documented as designed and checked by impersonation, not re-run.
- Future Dataflow jobs must pass `--service_account_email` for `beam-runner`; otherwise they start
  under the default account, which no longer has enough access.
- The default account keeps `datafusion.runner` and `dataproc.worker`. Removing them could break a
  Spark run on the default Dataproc setup. Follow-up once a custom compute profile is in use.

## Open items

- The Pub/Sub service agent holds `bigquery.dataEditor`. Its origin is not confirmed.
- `gh-eval` holds `aiplatform.user` at project level. Narrower than before, but not scoped to a
  resource.
- Not done in this module yet: the scheduled data-quality gate with alerting.
- Cost of this session: no billable resources were created. The Data Catalog API and policy tags
  are free; the test queries scanned only small columns.

## Files

- `01_least_privilege.sh` - the commands that were run, in order, as a record. Not meant to be
  re-run blindly.
- `02_policy_tags.sh` - the same, for the taxonomy, tag and column tagging.
- `03_dlp_inspect.py` - the DLP inspection script (`resumes` and `postings` modes), as run in Cloud Shell.
