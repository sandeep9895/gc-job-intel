# Demo: skill extraction and explainable candidate screening

A small FastAPI service on **synthetic data only**. It reuses the resume agent in `fde-field-kit/agent/` (its data models and
deterministic redaction) and adds a swappable model provider, versioned prompts, schema validation with retries and a Dockerfile.
Deployed to Cloud Run on 2026-12-29 as a private service (IAM only); see `deploy.sh` for the gated step.

## Endpoints
| Call | What it does |
|---|---|
| `GET /health` | Status, active prompt version, available versions |
| `POST /extract-skills` | `{"text": ...}` returns the skills named in a job description or resume. If the model fails, a small rule-based list answers and `source` says `fallback` |
| `POST /screen` | `{"resume_text", "job_description" or "required", "min_years"}` returns the fit band and score, an **illustrative** Trust Score breakdown, and the redacted resume |

How `/screen` works: the model extracts facts, plain code redacts names and contacts, the model checks the **redacted** resume against
the required skills and quotes evidence, and plain code applies the same strong/partial/weak rule as the existing agent
(a test keeps the two identical). Text fields are capped at 20,000 characters. Request bodies are not logged. Access control is Cloud Run IAM.

## The Trust Score here is illustrative
The breakdown (skill coverage 50, experience 25, quoted evidence 25, total 100) is a demonstration of an explainable score built from
named parts. It is **not** how Get Connected computes its Trust Score, and every response says so (`"illustrative": true`).

## Model provider and prompts
- `providers.py`: `GeminiProvider` (default, retries and validates the JSON shape) and `FakeProvider` (tests). Set `DEMO_PROVIDER` / `DEMO_MODEL` to change.
- `prompts/v1/*.txt`: prompts as files. Select with `PROMPT_VERSION`. Prompt comparisons come with the evaluation change.

## Run the tests (no cloud needed)
```
pip install -r requirements-ci.txt
pytest tests/test_demo.py
```

## Run locally against Gemini (Cloud Shell)
```
pip install -r demo/requirements.txt
python3 -m uvicorn demo.app:app --port 8080
curl -s localhost:8080/health
curl -s -X POST localhost:8080/screen -H 'content-type: application/json' -d @demo/fixtures/screen_request.json
```
`/screen` calls Gemini (a few cents at most per many calls) and needs your Cloud Shell sign-in. `/health` does not.

## Docker
```
docker build -f demo/Dockerfile -t gc-job-intel-demo .
```
CI builds this image and checks `/health` on every pull request.

## Deploy to Cloud Run (needs explicit approval)
`bash demo/deploy.sh` prints the plan and an estimate and changes nothing. It needs a runtime service account with
`roles/aiplatform.user` (created by hand as `demo-runner`; moving it into Terraform is a later change). Cloud Build also needs write access
to the image repository (see `infra/terraform/README.md`). Access is IAM-only unless `PUBLIC=yes`.
Scaling is min 0, max 2. Call an IAM-protected service with
`curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" <service url>/health`.

## Fixtures
`fixtures/` holds an invented resume and job description ("Jordan Avery", example.com addresses, 555 numbers). Do not put real personal data in them.
