#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PYTHONPATH="${PYTHONPATH:-}:$ROOT_DIR/src"

MODEL="${MODEL:-Qwen/Qwen2.5-7B-Instruct}"
PORT="${PORT:-8000}"
HOST="${HOST:-0.0.0.0}"
MAXLEN="${MAXLEN:-65536}"
TP_SIZE="${TP_SIZE:-1}"
EXTRA_ARGS=()

if [[ -n "${MAX_BATCH_TOKENS:-}" ]]; then
  EXTRA_ARGS+=("--max-num-batched-tokens" "${MAX_BATCH_TOKENS}")
fi
if [[ -n "${SAMPLING_PARALLELISM:-}" ]]; then
  EXTRA_ARGS+=("--max-num-seqs" "${SAMPLING_PARALLELISM}")
fi

echo "[baseline] 모델=${MODEL} 포트=${PORT} max_len=${MAXLEN}"
exec python -m vllm.entrypoints.openai.api_server \
  --model "${MODEL}" \
  --host "${HOST}" \
  --port "${PORT}" \
  --max-model-len "${MAXLEN}" \
  --tensor-parallel-size "${TP_SIZE}" \
  "${EXTRA_ARGS[@]}" \
  "$@"
