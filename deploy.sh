#!/bin/bash

# Google Cloud Run Deployment Script
# Usage: ./deploy.sh [project-id] [service-name] [region]

set -e

# Configuration
PROJECT_ID=${1:-"your-project-id"}
SERVICE_NAME=${2:-"media-processing-api"}
REGION=${3:-"us-central1"}
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

echo "🚀 Deploying ${SERVICE_NAME} to Google Cloud Run"
echo "Project: ${PROJECT_ID}"
echo "Region: ${REGION}"
echo "Image: ${IMAGE_NAME}"

# Check if gcloud is authenticated
echo "🔐 Checking gcloud authentication..."
gcloud auth list --filter=status:ACTIVE --format="value(account)"

# Enable required APIs
echo "⚙️ Enabling required APIs..."
gcloud services enable cloudbuild.googleapis.com \
    containerregistry.googleapis.com \
    run.googleapis.com \
    --project=${PROJECT_ID}

# Build and push Docker image
echo "🏗️ Building and pushing Docker image..."
gcloud builds submit --tag ${IMAGE_NAME} --project=${PROJECT_ID}

# Deploy to Cloud Run
echo "🚀 Deploying to Cloud Run..."
gcloud run deploy ${SERVICE_NAME} \
    --image=${IMAGE_NAME} \
    --platform=managed \
    --region=${REGION} \
    --allow-unauthenticated \
    --port=8000 \
    --memory=1Gi \
    --cpu=1 \
    --max-instances=10 \
    --concurrency=80 \
    --timeout=300 \
    --set-env-vars="DATABASE_URL=${DATABASE_URL}" \
    --set-env-vars="CLOUDINARY_CLOUD_NAME=${CLOUDINARY_CLOUD_NAME}" \
    --set-env-vars="CLOUDINARY_API_KEY=${CLOUDINARY_API_KEY}" \
    --set-env-vars="CLOUDINARY_API_SECRET=${CLOUDINARY_API_SECRET}" \
    --set-env-vars="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}" \
    --set-env-vars="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}" \
    --set-env-vars="AWS_REGION=${AWS_REGION}" \
    --set-env-vars="AWS_QUEUE_URL=${AWS_QUEUE_URL}" \
    --project=${PROJECT_ID}

# Get the service URL
SERVICE_URL=$(gcloud run services describe ${SERVICE_NAME} \
    --platform=managed \
    --region=${REGION} \
    --project=${PROJECT_ID} \
    --format="value(status.url)")

echo "✅ Deployment completed!"
echo "🌐 Service URL: ${SERVICE_URL}"
echo "📚 API Documentation: ${SERVICE_URL}/docs"
echo "🩺 Health Check: ${SERVICE_URL}/internal/sqs-status"
