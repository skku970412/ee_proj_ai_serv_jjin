#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KEY_DEFAULT="${ROOT_DIR}/storage_key"

# Prefer project venv if present.
if [ -d "${ROOT_DIR}/venv" ]; then
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/venv/bin/activate"
fi

export PYTHONPATH="${ROOT_DIR}"
export BUCKET_NAME="${BUCKET_NAME:-plate-detection-b7ac6.firebasestorage.app}"
export UPLOAD_PREFIX="${UPLOAD_PREFIX:-uploads/}"
export PROCESSED_PREFIX="${PROCESSED_PREFIX:-processed/}"
export FAILED_PREFIX="${FAILED_PREFIX:-failed/}"
export POLL_INTERVAL="${POLL_INTERVAL:-5}"
export DETECTION_CONF="${DETECTION_CONF:-0.2}"
export OCR_USE_GPU="${OCR_USE_GPU:-0}"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export PYTHONWARNINGS="${PYTHONWARNINGS:-ignore::FutureWarning}"

# If GOOGLE_APPLICATION_CREDENTIALS is not set, pick the first JSON under storage_key/.
if [ -z "${GOOGLE_APPLICATION_CREDENTIALS:-}" ]; then
  FIRST_KEY="$(find "${KEY_DEFAULT}" -maxdepth 1 -type f -name '*.json' | head -n 1 || true)"
  if [ -n "${FIRST_KEY}" ]; then
    export GOOGLE_APPLICATION_CREDENTIALS="${FIRST_KEY}"
    echo "GOOGLE_APPLICATION_CREDENTIALS set to ${GOOGLE_APPLICATION_CREDENTIALS}"
  else
    echo "No service account key found under ${KEY_DEFAULT}; set GOOGLE_APPLICATION_CREDENTIALS manually." >&2
    exit 1
  fi
fi

echo "Starting storage inference watcher..."
echo "BUCKET_NAME=${BUCKET_NAME}"
echo "UPLOAD_PREFIX=${UPLOAD_PREFIX}"
echo "PROCESSED_PREFIX=${PROCESSED_PREFIX}"
echo "POLL_INTERVAL=${POLL_INTERVAL}"
python "${ROOT_DIR}/tools/storage_infer.py"
