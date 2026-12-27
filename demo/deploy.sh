#!/usr/bin/env bash
# Deploys the demo to Cloud Run. SAFE BY DEFAULT: without CONFIRM=yes it only prints what it would do.
# Run from the repo root in Cloud Shell:   bash demo/deploy.sh
#   RUN_SA=<service account email>   runtime identity (needs roles/aiplatform.user; see demo/README.md)
#   CONFIRM=yes                      actually build and deploy (it spends money; read the estimate)
#   PUBLIC=yes                       allow unauthenticated calls (default: IAM-authenticated only)
set -euo pipefail

PROJECT="${PROJECT:-gc-job-intel}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-gc-job-intel-demo}"
REPO="${REPO:-gc-job-intel-demo}"
RUN_SA="${RUN_SA:?set RUN_SA to the runtime service account email}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}/${SERVICE}:$(git rev-parse --short HEAD)"
AUTH_FLAG="--no-allow-unauthenticated"
[ "${PUBLIC:-no}" = "yes" ] && AUTH_FLAG="--allow-unauthenticated"

cat <<EST
Plan:
  project ${PROJECT}, region ${REGION}, service ${SERVICE}
  image   ${IMAGE}
  runtime ${RUN_SA}
  access  ${AUTH_FLAG}
  scaling min 0, max 2 instances, 512Mi, request timeout 60s

Expected cost (judgment, not measured): Cloud Run scales to zero and is expected to stay inside the free
tier at demo traffic; Artifact Registry and Cloud Build add cents at this size; each /screen call makes
2-3 Gemini calls billed per token. Check current prices before approving.
EST

CMDS=(
  "gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com --project ${PROJECT}"
  "gcloud artifacts repositories create ${REPO} --repository-format=docker --location=${REGION} --project ${PROJECT}"
  "gcloud builds submit --project ${PROJECT} --region ${REGION} --config demo/cloudbuild.yaml --substitutions _IMAGE=${IMAGE} ."
  "gcloud run deploy ${SERVICE} --project ${PROJECT} --region ${REGION} --image ${IMAGE} --service-account ${RUN_SA} --min-instances 0 --max-instances 2 --memory 512Mi --timeout 60 ${AUTH_FLAG} --quiet"
)

if [ "${CONFIRM:-no}" != "yes" ]; then
  echo; echo "DRY RUN. Commands that would run:"; printf '  %s\n' "${CMDS[@]}"
  echo; echo "Nothing was changed. Re-run with CONFIRM=yes to deploy."; exit 0
fi

for c in "${CMDS[@]}"; do
  echo "+ $c"
  # the repository may already exist from an earlier run
  if [[ "$c" == *"repositories create"* ]]; then eval "$c" || true; else eval "$c"; fi
done
gcloud run services describe "${SERVICE}" --project "${PROJECT}" --region "${REGION}" --format='value(status.url)'
