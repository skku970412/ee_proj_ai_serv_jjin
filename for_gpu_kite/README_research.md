# KITE Research Pack — What to run & how to measure

This pack gives you **exact deliverables** promised in the research plan:
- **Instrumented connector** (`src/kite_runtime/kite_connector.py`) — Drop-in, logs KV events to `kite_kv_events.ndjson` and summary to `kite_kv_summary.json` (set `KITE_METRICS_OUTDIR`).
- **Ablation orchestrator** (`tools/run_ablation_ttl.sh`) — Loop TTLs and collect NDJSON + NVML.
- **Analysis tools**:
  - `tools/compute_rar_and_reuse_cdf.py` → `rar_by_ttl.csv`, `reuse_cdf.csv`
  - `tools/plot_ttl_vs_rar.py` → `ttl_vs_rar.png`
  - `tools/bench_kite.py` (seed, warmup)
  - `tools/align_pcie_latency.py` (optional)

## 1) Install & place
Copy the contents into your working repo root (e.g., `gpu-kite-2/GPU-kite-main/for_gpu_kite/`). Place:
- `src/kite_runtime/kite_connector.py` to overwrite the existing one (or update your import path).
- `tools/*` into your tools folder.

## 2) Enable metrics
Set env before launching vLLM:
```bash
export KITE_METRICS_ENABLE=true
export KITE_METRICS_OUTDIR=$PWD   # or a dedicated run folder
export KITE_METRICS_FLUSH_EVERY=50
```

## 3) Run (single trial)
Launch your KITE server (any method). Then:
```bash
python tools/bench_kite.py --model "Qwen/Qwen2.5-7B-Instruct" --duration 60 --concurrency 8 \
  --long-context 48000 --short-context 2048 --medium-context 8192 --mix "7:medium,12:short" \
  --outfile kite.ndjson

python tools/compute_rar_and_reuse_cdf.py --events kite_kv_events.ndjson --outdir .
python tools/plot_ttl_vs_rar.py --rar_csv rar_by_ttl.csv --out ttl_vs_rar.png
```

## 4) TTL ablation
```bash
SCRIPTS_DIR=$HOME/llama_young/for_gpu_kite/experiments/scripts \
MODEL="Qwen/Qwen2.5-7B-Instruct" MAXLEN=65536 \
tools/run_ablation_ttl.sh
```

## 5) Notes
- A **shadow hit** is attributed when the (layer,prefix) is still within TTL in our shadow index at load-time; it's a lower-bound proxy but consistent for comparative analysis.
- For **/metrics** scraping, just snapshot: `curl localhost:8000/metrics > metrics_kite.prom` and attach the file.
- Align NVML & latency by wall/relative time depending on your runbook; `align_pcie_latency.py` writes latency buckets you can merge with NVML.
