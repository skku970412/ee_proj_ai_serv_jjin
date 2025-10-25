#!/usr/bin/env python3
"""
NVML 기반 GPU 메트릭 수집기.

전력(W), GPU utilization(%), 메모리 사용량(MiB), PCIe TX/RX(KB/s)을
interval 주기로 CSV에 기록한다.
"""

from __future__ import annotations

import argparse
import csv
import signal
import sys
import time
from pathlib import Path
from typing import List

try:
    import pynvml
except ImportError as exc:  # pragma: no cover
    raise SystemExit("nvidia-ml-py3 패키지가 필요합니다.") from exc


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NVML 메트릭 수집기")
    parser.add_argument("--index", type=int, default=0, help="GPU index")
    parser.add_argument("--interval", type=float, default=0.5, help="샘플링 주기(초)")
    parser.add_argument(
        "--outfile",
        type=Path,
        default=Path("nvml.csv"),
        help="출력 CSV 경로",
    )
    return parser.parse_args()


def init_nvml():
    pynvml.nvmlInit()
    return pynvml.nvmlDeviceGetCount()


def collect_once(handle) -> List[float]:
    power_mw = pynvml.nvmlDeviceGetPowerUsage(handle)  # mW
    util = pynvml.nvmlDeviceGetUtilizationRates(handle)
    mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
    pcie_tx = pynvml.nvmlDeviceGetPcieThroughput(handle, pynvml.NVML_PCIE_UTIL_TX_BYTES)
    pcie_rx = pynvml.nvmlDeviceGetPcieThroughput(handle, pynvml.NVML_PCIE_UTIL_RX_BYTES)
    return [
        power_mw / 1000.0,
        util.gpu,
        util.memory,
        mem.used / (1024 ** 2),  # MiB
        mem.total / (1024 ** 2),
        pcie_tx,
        pcie_rx,
    ]


def main() -> None:
    args = parse_args()
    device_count = init_nvml()
    if args.index >= device_count:
        raise SystemExit(f"GPU index {args.index}가 유효하지 않습니다. 총 장치 수: {device_count}")
    handle = pynvml.nvmlDeviceGetHandleByIndex(args.index)

    running = True

    def handle_signal(signum, frame):
        nonlocal running
        running = False

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, handle_signal)

    args.outfile.parent.mkdir(parents=True, exist_ok=True)
    with args.outfile.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            [
                "timestamp",
                "power_w",
                "gpu_util_percent",
                "mem_util_percent",
                "mem_used_mib",
                "mem_total_mib",
                "pcie_tx_kb_s",
                "pcie_rx_kb_s",
            ]
        )
        while running:
            now = time.time()
            power_w, gpu_util, mem_util, mem_used, mem_total, pcie_tx, pcie_rx = collect_once(handle)
            writer.writerow(
                [
                    f"{now:.3f}",
                    f"{power_w:.3f}",
                    gpu_util,
                    mem_util,
                    f"{mem_used:.1f}",
                    f"{mem_total:.1f}",
                    pcie_tx,
                    pcie_rx,
                ]
            )
            fp.flush()
            time.sleep(args.interval)

    pynvml.nvmlShutdown()
    print(f"saved metrics -> {args.outfile}", file=sys.stderr)


if __name__ == "__main__":
    main()
