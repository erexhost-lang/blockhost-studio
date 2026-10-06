#!/usr/bin/env bash
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_NAME="trivia-sandbox:latest"
PROXY_IMAGE_NAME="trivia-egress-proxy:latest"

echo "Building Docker sandbox image: ${IMAGE_NAME}..."
docker build -t "${IMAGE_NAME}" -f "${DIR}/docker/Dockerfile.sandbox" "${DIR}"

echo "Building egress proxy image: ${PROXY_IMAGE_NAME}..."
docker build -t "${PROXY_IMAGE_NAME}" -f "${DIR}/docker/Dockerfile.egress-proxy" "${DIR}/docker"

echo "Successfully built ${IMAGE_NAME} and ${PROXY_IMAGE_NAME}!"
echo "Note: sandboxes auto-use gVisor runsc when it is installed on the host."
