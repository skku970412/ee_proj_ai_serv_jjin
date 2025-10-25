#!/usr/bin/env python3
import sys, json, math, argparse

def pct(v, p):
    if not v: return float('nan')
    v2 = sorted(v); k = int((p/100.0) * (len(v2)-1))
    return v2[k]

def summarize(path):
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    ok = [r for r in rows if r.get("status")==200]
    e2e = [r["e2e_ms"] for r in ok if "e2e_ms" in r]
    ttft = [r["ttft_ms"] for r in ok if r.get("ttft_ms") is not None]
    return {
        "n": len(rows),
        "ok": len(ok),
        "e2e_p50": pct(e2e,50),
        "e2e_p95": pct(e2e,95),
        "e2e_p99": pct(e2e,99),
        "ttft_p50": pct(ttft,50) if ttft else float('nan'),
        "ttft_p95": pct(ttft,95) if ttft else float('nan'),
        "ttft_p99": pct(ttft,99) if ttft else float('nan'),
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", help="NDJSON results")
    args = ap.parse_args()
    files = args.files or ["baseline.ndjson","lmcache.ndjson","kite.ndjson"]
    print("file,n,ok,e2e_p50,e2e_p95,e2e_p99,ttft_p50,ttft_p95,ttft_p99")
    for f in files:
        try:
            s = summarize(f)
            print(f"{f},{s['n']},{s['ok']},{s['e2e_p50']:.1f},{s['e2e_p95']:.1f},{s['e2e_p99']:.1f},{s['ttft_p50']:.1f},{s['ttft_p95']:.1f},{s['ttft_p99']:.1f}")
        except Exception as e:
            print(f"{f},-,ERROR: {e}")
