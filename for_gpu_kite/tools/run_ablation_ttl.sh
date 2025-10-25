#!/usr/bin/env bash
set -euo pipefail
# run_ablation_ttl.sh
# Orchestrates KITE server runs for a set of TTLs.
# Requires: SCRIPTS_DIR pointing to run_vllm_kite.sh, MODEL, MAXLEN.
# Optional: TOOLS_DIR for bench_kite.py and metrics_nvml.py

: "${SCRIPTS_DIR:?Set SCRIPTS_DIR to the directory containing run_vllm_kite.sh}"
: "${MODEL:?Set MODEL}"
: "${MAXLEN:?Set MAXLEN}"

TOOLS_DIR="${TOOLS_DIR:-./tools}"
OUTBASE="${OUTBASE:-.}"
TTL_LIST="${TTL_LIST:-0.25 0.5 0.75 1.5}"
DUR="${DUR:-60}"
CONC="${CONC:-8}"
LONG="${LONG:-48000}"
SHORT="${SHORT:-2048}"
MED="${MED:-8192}"
MIX="${MIX:-7:medium,12:short}"
PORT="${PORT:-8000}"

start_server() {
  local ttl="$1"
  echo "[ABLT] starting KITE server TTL=${ttl}s"
  SHADOW_TTL="$ttl" PORT="$PORT" MODEL="$MODEL" MAXLEN="$MAXLEN" \
    "$SCRIPTS_DIR"/run_vllm_kite.sh > "kite_ttl_${ttl}.log" 2>&1 &
  echo $! > .kite_server_pid
  # wait for readiness
  for i in {1..60}; do
    if curl -s "http://127.0.0.1:${PORT}/v1/models" >/dev/null; then
      echo "[ABLT] server ready (ttl=$ttl)"
      return 0
    fi
    sleep 1
  done
  echo "Server failed to start"; exit 1
}

stop_server() {
  if [[ -f .kite_server_pid ]]; then
    kill "$(cat .kite_server_pid)" || true
    rm -f .kite_server_pid
  fi
}

trap stop_server EXIT

for ttl in $TTL_LIST; do
  stop_server
  start_server "$ttl"
  # run NVML and bench in parallel
  python "$TOOLS_DIR/metrics_nvml.py" --index 0 --interval 0.5 --outfile "${OUTBASE}/nvml_kite_ttl_${ttl}.csv" &
  NVML_PID=$!
  python "$TOOLS_DIR/bench_kite.py" --model "$MODEL" --duration "$DUR" --concurrency "$CONC" \
    --long-context "$LONG" --short-context "$SHORT" --medium-context "$MED" --mix "$MIX" \
    --outfile "${OUTBASE}/kite_ttl_${ttl}.ndjson"
  kill "$NVML_PID" || true
done

stop_server
echo "[ABLT] done."
