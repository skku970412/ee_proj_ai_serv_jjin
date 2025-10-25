#!/usr/bin/env python3
"""
혼합 길이 트래픽을 생성해 vLLM OpenAI 서버의 지연(p50/p95/p99)과 처리율을 측정한다.

요청은 `/v1/completions` 엔드포인트로 전송되며, 스트리밍 응답을 파싱해
TTFT(Time-To-First-Token)과 E2E 시간을 측정한다.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time
from dataclasses import dataclass, asdict
from functools import partial
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import httpx


@dataclass
class RequestSpec:
    kind: str
    prompt_tokens: int


@dataclass
class ResultRow:
    kind: str
    prompt_tokens: int
    completion_tokens: int
    ttft_ms: float
    e2e_ms: float
    success: bool
    error: str | None = None


def parse_mix(mix: str) -> List[Tuple[int, str]]:
    """
    "7:medium,12:short" 형태를 (7,"medium"), (12,"short") 리스트로 변환.
    """
    pairs: List[Tuple[int, str]] = []
    for raw in mix.split(","):
        weight_str, label = raw.split(":")
        pairs.append((int(weight_str.strip()), label.strip()))
    return pairs


def build_specs(args: argparse.Namespace) -> Dict[str, RequestSpec]:
    return {
        "short": RequestSpec("short", args.short_context),
        "medium": RequestSpec("medium", args.medium_context),
        "long": RequestSpec("long", args.long_context),
    }


async def issue_request(
    client: httpx.AsyncClient,
    base_url: str,
    model: str,
    spec: RequestSpec,
    temperature: float,
    max_tokens: int,
) -> ResultRow:
    prompt = f"Summarize the following text in Korean:\n{'A' * spec.prompt_tokens}"
    payload = {
        "model": model,
        "prompt": prompt,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
    }

    start = time.perf_counter()
    ttft = None
    received = 0
    try:
        async with client.stream("POST", f"{base_url}/completions", json=payload, timeout=None) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line:
                    continue
                if ttft is None:
                    ttft = (time.perf_counter() - start) * 1000.0
                if line.startswith("data: ") and line.strip() != "data: [DONE]":
                    try:
                        chunk = json.loads(line[6:])
                        delta = chunk.get("choices", [{}])[0].get("text", "")
                        received += len(delta.split())
                    except json.JSONDecodeError:
                        continue
    except Exception as exc:
        end = time.perf_counter()
        return ResultRow(
            kind=spec.kind,
            prompt_tokens=spec.prompt_tokens,
            completion_tokens=received,
            ttft_ms=ttft or (end - start) * 1000.0,
            e2e_ms=(end - start) * 1000.0,
            success=False,
            error=str(exc),
        )

    end = time.perf_counter()
    ttft = ttft or (end - start) * 1000.0
    return ResultRow(
        kind=spec.kind,
        prompt_tokens=spec.prompt_tokens,
        completion_tokens=received,
        ttft_ms=ttft,
        e2e_ms=(end - start) * 1000.0,
        success=True,
    )


async def worker_loop(
    stop_at: float,
    semaphore: asyncio.Semaphore,
    client: httpx.AsyncClient,
    chooser,
    args: argparse.Namespace,
    results: List[ResultRow],
) -> None:
    while time.time() < stop_at:
        spec = chooser()
        async with semaphore:
            result = await issue_request(
                client,
                base_url=args.base_url,
                model=args.model,
                spec=spec,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
            )
            results.append(result)


def summarize_metrics(rows: Iterable[ResultRow], field: str) -> Dict[str, float]:
    values = [getattr(r, field) for r in rows if r.success]
    if not values:
        return {"p50": float("nan"), "p95": float("nan"), "p99": float("nan")}
    return {
        "p50": statistics.median(values),
        "p95": percentile(values, 95),
        "p99": percentile(values, 99),
    }


def percentile(values: List[float], q: float) -> float:
    if not values:
        return float("nan")
    values = sorted(values)
    k = (len(values) - 1) * q / 100.0
    f = int(k)
    c = min(f + 1, len(values) - 1)
    if f == c:
        return values[int(k)]
    d0 = values[f] * (c - k)
    d1 = values[c] * (k - f)
    return d0 + d1


def sample_selector(spec_map: Dict[str, RequestSpec], mix: List[Tuple[int, str]]):
    total = sum(weight for weight, _ in mix)
    population: List[Tuple[int, str]] = []
    acc = 0
    for weight, label in mix:
        acc += weight
        population.append((acc, label))

    def choose() -> RequestSpec:
        r = random.randint(1, total)
        for threshold, label in population:
            if r <= threshold:
                return spec_map[label]
        return spec_map[mix[-1][1]]

    return choose


def write_results(rows: Iterable[ResultRow], outfile: Path) -> None:
    outfile.parent.mkdir(parents=True, exist_ok=True)
    with outfile.open("w", encoding="utf-8") as fp:
        for row in rows:
            fp.write(json.dumps(asdict(row), ensure_ascii=False) + "\n")


def print_summary(rows: List[ResultRow]) -> None:
    success = [r for r in rows if r.success]
    failures = len(rows) - len(success)
    print(f"총 요청 {len(rows)}건 / 성공 {len(success)}건 / 실패 {failures}건")
    for field in ("ttft_ms", "e2e_ms"):
        metrics = summarize_metrics(success, field)
        print(f"{field}: p50={metrics['p50']:.2f} ms, "
              f"p95={metrics['p95']:.2f} ms, p99={metrics['p99']:.2f} ms")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="KITE-lite 혼합 트래픽 벤치마크")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--model", required=True, help="서버에 로딩된 모델 이름")
    parser.add_argument("--duration", type=int, default=60, help="실행 시간 (초)")
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--short-context", type=int, default=2048)
    parser.add_argument("--medium-context", type=int, default=8192)
    parser.add_argument("--long-context", type=int, default=48000)
    parser.add_argument("--mix", default="7:medium,12:short,1:long")
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--temperature", type=float, default=0.6)
    parser.add_argument("--outfile", type=Path, default=Path("kite.ndjson"))
    return parser.parse_args()


async def main_async(args: argparse.Namespace) -> None:
    specs = build_specs(args)
    chooser = sample_selector(specs, parse_mix(args.mix))
    semaphore = asyncio.Semaphore(args.concurrency)
    timeout_at = time.time() + args.duration
    results: List[ResultRow] = []

    async with httpx.AsyncClient(timeout=None) as client:
        workers = [
            asyncio.create_task(
                worker_loop(timeout_at, semaphore, client, chooser, args, results)
            )
            for _ in range(args.concurrency)
        ]
        await asyncio.gather(*workers, return_exceptions=True)

    write_results(results, args.outfile)
    print_summary(results)


def main() -> None:
    args = parse_args()
    random.seed(42)
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
