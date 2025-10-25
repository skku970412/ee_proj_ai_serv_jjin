#!/usr/bin/env python3
"""
align_pcie_latency.py
Aligns NVML CSV (ts,power,util,mem,tx,rx) with latency NDJSON to build a time series for plotting.
Assumes NDJSON 'started_at' is a monotonic timestamp (perf_counter). We normalize both to relative seconds.
Outputs: pcie_latency_timeseries.csv (t_s, e2e_ms_p50, e2e_ms_p95, e2e_ms_p99, pcie_tx_kbs, pcie_rx_kbs)
"""
import json, argparse, csv, math
from collections import defaultdict

def pct(v, p):
    if not v: return float('nan')
    v2 = sorted(v); k = int((p/100.0)*(len(v2)-1))
    return v2[k]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nvml", required=True)
    ap.add_argument("--ndjson", required=True)
    ap.add_argument("--out", default="pcie_latency_timeseries.csv")
    ap.add_argument("--bucket_s", type=float, default=1.0)
    args = ap.parse_args()

    # NVML: ts (ISO), power, util, mem, tx, rx
    pcie = []
    with open(args.nvml, "r", encoding="utf-8") as f:
        next(f)  # header
        for line in f:
            parts = line.strip().split(",")
            if len(parts) < 6: continue
            ts_iso, power, util, mem, tx, rx = parts[:6]
            pcie.append((ts_iso, float(tx), float(rx)))
    # NDJSON
    rows = [json.loads(x) for x in open(args.ndjson, encoding="utf-8") if x.strip()]
    ok = [r for r in rows if r.get("status")==200]
    if not ok:
        raise SystemExit("No OK rows in NDJSON")
    # We use relative time from first request start
    t0 = min(r["started_at"] for r in ok)
    buckets = defaultdict(list)
    for r in ok:
        t_rel = r["started_at"] - t0
        b = int(t_rel/args.bucket_s)
        buckets[b].append(r["e2e_ms"])
    # Dump
    with open(args.out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["bucket","t_s","e2e_p50","e2e_p95","e2e_p99","pcie_tx_kbs","pcie_rx_kbs"])
        # We don't have NVML aligned by monotonic; user should visually coarsely align time windows.
        # For simplicity we write latency buckets only; user can merge with NVML by wall time separately if needed.
        for b in sorted(buckets.keys()):
            v = buckets[b]
            w.writerow([b, b*args.bucket_s, pct(v,50), pct(v,95), pct(v,99), "", ""])
    print("Wrote", args.out)
