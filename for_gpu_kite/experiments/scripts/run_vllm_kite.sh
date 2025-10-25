#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export PYTHONPATH="${PYTHONPATH:-}:$ROOT_DIR/src"

MODEL="${MODEL:-Qwen/Qwen2.5-7B-Instruct}"
PORT="${PORT:-8002}"
HOST="${HOST:-0.0.0.0}"
MAXLEN="${MAXLEN:-65536}"
TP_SIZE="${TP_SIZE:-1}"
CPU_POOL_GB="${LMCACHE_MAX_LOCAL_CPU_SIZE:-24.0}"
SHADOW_TTL="${SHADOW_TTL:-0.75}"
EXTRA_ARGS=()

if [[ -n "${MAX_BATCH_TOKENS:-}" ]]; then
  EXTRA_ARGS+=("--max-num-batched-tokens" "${MAX_BATCH_TOKENS}")
fi

export LMCACHE_MAX_LOCAL_CPU_SIZE="${CPU_POOL_GB}"
export SHADOW_TTL

KV_CFG='{"type":"dynamic","module":"kite_connector","callable":"build_connector_config"}'

echo "[kite-lite] 모델=${MODEL} 포트=${PORT} max_len=${MAXLEN} cpu_pool=${CPU_POOL_GB}GB shadow_ttl=${SHADOW_TTL}s"
exec python -m vllm.entrypoints.openai.api_server \
  --model "${MODEL}" \
  --host "${HOST}" \
  --port "${PORT}" \
  --max-model-len "${MAXLEN}" \
  --tensor-parallel-size "${TP_SIZE}" \
  --kv-transfer-config "${KV_CFG}" \
  "${EXTRA_ARGS[@]}" \
  "$@"
