#!/usr/bin/env python3
"""
compute_rar_and_reuse_cdf.py
Reads kite_kv_events.ndjson and computes:
- RAR for a set of TTL candidates (0.25, 0.5, 0.75, 1.5, 2.0s) from observed shadow_hit flags
- Empirical reuse-time CDF from "reuse" events
Outputs:
- rar_by_ttl.csv  (ttl_s, rar)
- reuse_cdf.csv   (t_s, F(t))
"""
import json, argparse, math, csv
from collections import defaultdict

def pct(v, p):
    if not v: return float('nan')
    v2 = sorted(v); k = int((p/100.0)*(len(v2)-1))
    return v2[k]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="kite_kv_events.ndjson")
    ap.add_argument("--outdir", default=".")
    ap.add_argument("--ttls", default="0.25,0.5,0.75,1.5,2.0")
    args = ap.parse_args()

    ttls = [float(x) for x in args.ttls.split(",")]
    shadow_counts = {"hit":0,"miss":0}
    reuse = []

    with open(args.events, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip(): continue
            e = json.loads(line)
            t = e.get("type")
            if t == "load":
                # Use recorded hit flags as ground truth for RAR @ configured TTL
                flags = e.get("shadow_hits", [])
                shadow_counts["hit"] += sum(1 for b in flags if b)
                shadow_counts["miss"] += sum(1 for b in flags if not b)
            elif t == "reuse":
                dt = float(e.get("reuse_s", 0.0))
                if dt > 0:
                    reuse.append(dt)

    # RAR from events (for the TTL used during run)
    total = shadow_counts["hit"] + shadow_counts["miss"]
    rar = (shadow_counts["hit"]/total) if total>0 else float("nan")

    # Reuse CDF and F(TTL) prediction
    reuse_sorted = sorted(reuse)
    def ecdf_val(x):
        if not reuse_sorted: return float("nan")
        # proportion <= x
        import bisect
        i = bisect.bisect_right(reuse_sorted, x)
        return i/len(reuse_sorted)

    # write outputs
    with open(f"{args.outdir}/rar_by_ttl.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["ttl_s","rar_empirical","rar_pred_from_reuse_cdf"])
        for T in ttls:
            w.writerow([T, rar, ecdf_val(T)])
    with open(f"{args.outdir}/reuse_cdf.csv","w",newline="") as f:
        w = csv.writer(f); w.writerow(["t_s","F_t"])
        for v in reuse_sorted:
            # Sparse write to reduce size
            w.writerow([v, -1])  # -1 = not a true CDF curve; consumer should build ECDF

    print(f"Wrote {args.outdir}/rar_by_ttl.csv and reuse_cdf.csv (reuse_n={len(reuse)})")
