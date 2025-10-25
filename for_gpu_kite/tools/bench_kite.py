#!/usr/bin/env python3
from __future__ import annotations
import asyncio, json, os, random, time, argparse
from dataclasses import dataclass, asdict
from typing import Optional, List
import httpx

def _mk_payload(model: str, prompt: str, max_tokens: int = 64, stream: bool = True) -> dict:
    return {"model": model, "prompt": prompt, "max_tokens": max_tokens, "temperature": 0.0, "top_p": 0.95, "stream": stream}

def make_dummy_text(tokens: int) -> str:
    return ("word " * tokens) + "\n"

@dataclass
class Result:
    kind: str
    prompt_tokens: int
    gen_tokens: int
    started_at: float
    ttft_ms: Optional[float]
    e2e_ms: float
    status: int
    error: Optional[str]

async def issue_request(client: httpx.AsyncClient, url: str, model: str, prompt_tokens: int, kind: str, stream: bool = True) -> Result:
    prompt = f"[{kind}] " + make_dummy_text(prompt_tokens)
    payload = _mk_payload(model, prompt, max_tokens=64, stream=stream)
    started = time.perf_counter()
    ttft_ms: Optional[float] = None
    try:
        if stream:
            ttft_done = False
            async with client.stream("POST", f"{url}/completions", json=payload, timeout=None) as r:
                status = r.status_code
                async for line in r.aiter_lines():
                    if not line: continue
                    if line.startswith("data: "):
                        data = line[len("data: "):].strip()
                        if data == "[DONE]": break
                        ev = json.loads(data)
                        if (not ttft_done) and ev.get("choices"):
                            ttft_ms = (time.perf_counter() - started)*1000.0
                            ttft_done = True
                e2e_ms = (time.perf_counter() - started)*1000.0
                return Result(kind, prompt_tokens, 64, started, ttft_ms, e2e_ms, status, None)
        else:
            r = await client.post(f"{url}/completions", json=payload, timeout=None)
            e2e_ms = (time.perf_counter() - started)*1000.0
            return Result(kind, prompt_tokens, 64, started, None, e2e_ms, r.status_code, None)
    except Exception as e:
        e2e_ms = (time.perf_counter() - started)*1000.0
        return Result(kind, prompt_tokens, 64, started, ttft_ms, e2e_ms, 599, repr(e))

async def long_context_driver(client: httpx.AsyncClient, url: str, model: str, long_tokens: int, interval_s: float, stop_event: asyncio.Event, out: asyncio.Queue):
    while not stop_event.is_set():
        res = await issue_request(client, url, model, long_tokens, "long", stream=True)
        await out.put(res)
        await asyncio.sleep(interval_s)

async def mixed_short_medium(client: httpx.AsyncClient, url: str, model: str, short_tokens: int, med_tokens: int, mix: List[str], concurrency: int, duration_s: int, out: asyncio.Queue, seed: int):
    rng = random.Random(seed)
    kinds = []
    for spec in mix:
        n, k = spec.split(":")
        kinds += [k] * int(n)
    async def worker(stop_at: float, wseed: int):
        wrng = random.Random(wseed)
        while time.time() < stop_at:
            kind = wrng.choice(kinds)
            toks = med_tokens if kind == "medium" else short_tokens
            res = await issue_request(client, url, model, toks, kind, stream=True)
            await out.put(res)
    stop_at = time.time() + duration_s
    tasks = [asyncio.create_task(worker(stop_at, rng.randint(1, 10_000_000))) for _ in range(concurrency)]
    await asyncio.gather(*tasks)

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("VLLM_URL", "http://127.0.0.1:8000/v1"))
    ap.add_argument("--model", required=True)
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--long-context", type=int, default=48000)
    ap.add_argument("--long-interval", type=float, default=0.5)
    ap.add_argument("--short-context", type=int, default=2048)
    ap.add_argument("--medium-context", type=int, default=8192)
    ap.add_argument("--mix", default="7:medium,12:short")
    ap.add_argument("--outfile", default="results.ndjson")
    ap.add_argument("--seed", type=int, default=2025)
    ap.add_argument("--warmup-sec", type=float, default=10.0, help="exclude first W seconds from quick summary")
    args = ap.parse_args()

    mix = [x.strip() for x in args.mix.split(",") if x.strip()]
    out_q: asyncio.Queue = asyncio.Queue()
    stop_event = asyncio.Event()
    async with httpx.AsyncClient(timeout=None) as client:
        long_task = asyncio.create_task(long_context_driver(client, args.url, args.model, args.long_context, args.long_interval, stop_event, out_q))
        mixed_task = asyncio.create_task(mixed_short_medium(client, args.url, args.model, args.short_context, args.medium_context, mix, args.concurrency, args.duration, out_q, args.seed))
        async def collector():
            with open(args.outfile, "w", encoding="utf-8") as f:
                while not (mixed_task.done() and out_q.empty()):
                    try:
                        res = await asyncio.wait_for(out_q.get(), timeout=0.5)
                        f.write(json.dumps(asdict(res)) + "\n")
                    except asyncio.TimeoutError:
                        pass
            stop_event.set()
        await asyncio.gather(mixed_task, collector())
        await long_task

    # quick summary with warmup exclusion
    rows = [json.loads(x) for x in open(args.outfile, encoding="utf-8")]
    if not rows:
        print("No rows")
        return
    t0 = min(r["started_at"] for r in rows)
    rows = [r for r in rows if (r["started_at"] - t0) >= args.warmup_sec]
    ok = [r for r in rows if r.get("status")==200]
    e2e = sorted([r["e2e_ms"] for r in ok if "e2e_ms" in r])
    ttft = sorted([r["ttft_ms"] for r in ok if r.get("ttft_ms") is not None])
    def pct(v, p):
        import math
        if not v: return float("nan")
        k = int((p/100.0)*(len(v)-1))
        return v[k]
    print(f"OK={len(ok)}/{len(rows)} E2E p50={pct(e2e,50):.1f} p95={pct(e2e,95):.1f} p99={pct(e2e,99):.1f} | TTFT p50={pct(ttft,50):.1f} p95={pct(ttft,95):.1f} p99={pct(ttft,99):.1f}")
if __name__ == "__main__":
    asyncio.run(main())
