param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [Parameter(Mandatory = $true)][string]$DatabaseUrl,
    [Parameter(Mandatory = $true)][string]$JwtSecretKey,
    [string]$Region = "asia-south1",
    [string]$RepoName = "creamos"
)

$ErrorActionPreference = "Stop"

$Registry = "$Region-docker.pkg.dev/$ProjectId/$RepoName"
$ApiImage = "$Registry/creamos-api:latest"
$WebImage = "$Registry/creamos-web:latest"

Write-Host "1. Enabling required GCP services..."
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project $ProjectId

Write-Host "2. Ensuring Artifact Registry repository exists..."
gcloud artifacts repositories describe $RepoName --location $Region --project $ProjectId 2>$null
if ($LASTEXITCODE -ne 0) {
    gcloud artifacts repositories create $RepoName --repository-format=docker --location=$Region --project $ProjectId
}

Write-Host "3. Building and deploying creamos-api..."
gcloud builds submit . --config deploy/cloudbuild-api.yaml --substitutions "_IMAGE=$ApiImage" --project $ProjectId

gcloud run deploy creamos-api `
    --image $ApiImage `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8000 `
    --set-env-vars "DATABASE_URL=$DatabaseUrl,JWT_SECRET_KEY=$JwtSecretKey,LOG_FORMAT=json,LOG_LEVEL=INFO" `
    --project $ProjectId

$ApiUrl = gcloud run services describe creamos-api --region $Region --project $ProjectId --format "value(status.url)"
Write-Host "API deployed at: $ApiUrl"

Write-Host "4. Building and deploying creamos-web..."
gcloud builds submit . --config deploy/cloudbuild-web.yaml --substitutions "_IMAGE=$WebImage,_VITE_API_BASE_URL=$ApiUrl" --project $ProjectId

gcloud run deploy creamos-web `
    --image $WebImage `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --project $ProjectId

$WebUrl = gcloud run services describe creamos-web --region $Region --project $ProjectId --format "value(status.url)"

Write-Host "5. Updating API CORS_ORIGINS for $WebUrl..."
gcloud run services update creamos-api `
    --region $Region `
    --update-env-vars "CORS_ORIGINS=$WebUrl" `
    --project $ProjectId

Write-Host ""
Write-Host "Deployment complete!"
Write-Host "Frontend URL (for resume): $WebUrl"
Write-Host "Backend API URL:           $ApiUrl"
