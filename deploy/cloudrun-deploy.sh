#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   PROJECT_ID=my-gcp-project DATABASE_URL="postgresql://..." JWT_SECRET_KEY="..." ./deploy/cloudrun-deploy.sh

PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID}"
DATABASE_URL="${DATABASE_URL:?Set DATABASE_URL}"
JWT_SECRET_KEY="${JWT_SECRET_KEY:?Set JWT_SECRET_KEY}"
REGION="${REGION:-asia-south1}"
REPO_NAME="${REPO_NAME:-creamos}"

REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}"
API_IMAGE="${REGISTRY}/creamos-api:latest"
WEB_IMAGE="${REGISTRY}/creamos-web:latest"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project "${PROJECT_ID}"

if ! gcloud artifacts repositories describe "${REPO_NAME}" --location "${REGION}" --project "${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${REPO_NAME}" --repository-format=docker --location="${REGION}" --project "${PROJECT_ID}"
fi

gcloud builds submit . --config deploy/cloudbuild-api.yaml --substitutions "_IMAGE=${API_IMAGE}" --project "${PROJECT_ID}"

gcloud run deploy creamos-api \
  --image "${API_IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8000 \
  --set-env-vars "APP_ENV=production,TRUST_PROXY_HEADERS=true,TRUSTED_PROXY_COUNT=1,DATABASE_URL=${DATABASE_URL},JWT_SECRET_KEY=${JWT_SECRET_KEY},LOG_FORMAT=json,LOG_LEVEL=INFO" \
  --project "${PROJECT_ID}"

API_URL="$(gcloud run services describe creamos-api --region "${REGION}" --project "${PROJECT_ID}" --format 'value(status.url)')"

gcloud builds submit . --config deploy/cloudbuild-web.yaml --substitutions "_IMAGE=${WEB_IMAGE},_VITE_API_BASE_URL=${API_URL}" --project "${PROJECT_ID}"

gcloud run deploy creamos-web \
  --image "${WEB_IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --project "${PROJECT_ID}"

WEB_URL="$(gcloud run services describe creamos-web --region "${REGION}" --project "${PROJECT_ID}" --format 'value(status.url)')"

gcloud run services update creamos-api \
  --region "${REGION}" \
  --update-env-vars "CORS_ORIGINS=${WEB_URL}" \
  --project "${PROJECT_ID}"

echo "Deployment complete!"
echo "Frontend URL (for resume): ${WEB_URL}"
echo "Backend API URL:           ${API_URL}"
