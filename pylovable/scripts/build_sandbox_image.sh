#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="trivia-sandbox:latest"

echo "Building Docker sandbox image: ${IMAGE_NAME}..."
docker build -t "${IMAGE_NAME}" -f "${DIR}/docker/Dockerfile.sandbox" "${DIR}"

echo "Successfully built ${IMAGE_NAME}!"
