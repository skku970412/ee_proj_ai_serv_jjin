#!/usr/bin/env python3
import json, argparse
import matplotlib.pyplot as plt

def load_latencies(path):
    r = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    ok = [x for x in r if x.get("status")==200]
    e2e = sorted([x["e2e_ms"] for x in ok if "e2e_ms" in x])
    ttft = sorted([x["ttft_ms"] for x in ok if x.get("ttft_ms") is not None])
    return e2e, ttft

def plot_cdf(values, label):
    if not values: return
    n = len(values)
    xs = values
    ys = [ (i+1)/n for i in range(n) ]
    plt.plot(xs, ys, label=label)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help="NDJSON files to compare")
    ap.add_argument("--out", default="latency_cdf.png")
    ap.add_argument("--metric", default="e2e", choices=["e2e","ttft"])
    args = ap.parse_args()

    plt.figure()
    for f in args.files:
        e2e, ttft = load_latencies(f)
        plot_cdf(e2e if args.metric=="e2e" else ttft, f)
    plt.xlabel(("E2E" if args.metric=="e2e" else "TTFT") + " latency (ms)")
    plt.ylabel("CDF")
    plt.legend()
    plt.tight_layout()
    plt.savefig(args.out)
    print("Wrote", args.out)
