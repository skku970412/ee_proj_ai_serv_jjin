#!/usr/bin/env python3
"""
plot_ttl_vs_rar.py
Reads rar_by_ttl.csv and makes a simple plot of empirical RAR (fixed per run) vs predicted RAR(F(TTL)).
"""
import csv, argparse
import matplotlib.pyplot as plt

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rar_csv", default="rar_by_ttl.csv")
    ap.add_argument("--out", default="ttl_vs_rar.png")
    args = ap.parse_args()

    ttls=[]; rar_emp=[]; rar_pred=[]
    with open(args.rar_csv,"r") as f:
        r=csv.reader(f); next(r)
        for row in r:
            ttls.append(float(row[0])); rar_emp.append(float(row[1])); rar_pred.append(float(row[2]))
    plt.figure()
    plt.plot(ttls, rar_emp, marker="o", label="Empirical RAR (run TTL)")
    plt.plot(ttls, rar_pred, marker="x", label="Predicted RAR from reuse CDF")
    plt.xlabel("TTL (s)")
    plt.ylabel("RAR")
    plt.legend()
    plt.tight_layout()
    plt.savefig(args.out)
    print("Wrote", args.out)
