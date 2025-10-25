# SPDX-License-Identifier: Apache-2.0
"""
KiteShadowConnectorV1 (instrumented) — Non-exclusive KV shadow with TTL + metrics.
Drop-in replacement for src/kite_runtime/kite_connector.py

What it adds:
- Shadow "pin" with TTL (same behavior as before)
- Internal "shadow index" keyed by (layer_name, prefix_hash) with expiry → used to classify shadow hits
- Reuse-time logging: first_seen / last_seen timestamps per (layer,prefix_hash) to compute reuse intervals
- Event NDJSON sink: writes to KITE_METRICS_OUTDIR (default: .) as kite_kv_events.ndjson
- Summary JSON sink: kite_kv_summary.json (counters, basic latency stats)

Config via env:
- KITE_METRICS_ENABLE=true|false
- KITE_METRICS_OUTDIR=/abs/path
- KITE_METRICS_FLUSH_EVERY=50    # events
- KITE_METRICS_TIME_ORIGIN=monotonic|wall   # timestamps base

Notes:
- We infer "prefix tokens" from connector_metadata.requests (token_ids or prompt_token_ids).
- A "shadow hit" is counted if at load time the (layer,prefix_hash) is present and unexpired.
- This provides a lower-bound proxy for true CPU-shadow hits; it is consistent for comparative studies.
"""
from __future__ import annotations
from typing import Any, Dict, Optional, List, Tuple
import os, time, json, threading, hashlib

try:
    from vllm.distributed.kv_transfer.kv_connector.v1.base import KVConnectorBase_V1
    from vllm.distributed.kv_transfer.kv_connector.v1.types import ForwardContext
except Exception as e:
    raise RuntimeError("vLLM V1 KVConnector base not found. Ensure vLLM V1 is installed.") from e

# ---- Metrics helper ---------------------------------------------------------

class _KiteMetrics:
    def __init__(self):
        self.enabled = os.environ.get("KITE_METRICS_ENABLE", "true").lower() != "false"
        self.outdir = os.environ.get("KITE_METRICS_OUTDIR", ".")
        self.flush_every = int(os.environ.get("KITE_METRICS_FLUSH_EVERY", "50"))
        self.time_origin = os.environ.get("KITE_METRICS_TIME_ORIGIN", "monotonic")
        self._events: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._counters = {
            "save": 0, "pin": 0, "load": 0, "load_shadow_hit": 0, "load_shadow_miss": 0,
            "shadow_expire": 0
        }
        self._lat_load_ms: List[float] = []
        self._last_use: Dict[Tuple[str, str], float] = {}   # (layer, prefix_hash) -> last_ts
        self._reuse_samples: List[float] = []

    def _now(self) -> float:
        return time.monotonic() if self.time_origin == "monotonic" else time.time()

    def _ev(self, **kw):
        if not self.enabled: return
        with self._lock:
            self._events.append(kw)
            if len(self._events) >= self.flush_every:
                self.flush()

    def flush(self):
        if not self.enabled: return
        os.makedirs(self.outdir, exist_ok=True)
        path = os.path.join(self.outdir, "kite_kv_events.ndjson")
        with self._lock:
            if not self._events:
                return
            with open(path, "a", encoding="utf-8") as f:
                for e in self._events:
                    f.write(json.dumps(e) + "\n")
            self._events.clear()
            # summary
            summ = {
                "counters": dict(self._counters),
                "lat_load_ms": {
                    "n": len(self._lat_load_ms),
                    "p50": _pct(self._lat_load_ms, 50),
                    "p95": _pct(self._lat_load_ms, 95),
                    "p99": _pct(self._lat_load_ms, 99),
                },
                "reuse_samples": {
                    "n": len(self._reuse_samples)
                },
                "time_origin": self.time_origin,
            }
            with open(os.path.join(self.outdir, "kite_kv_summary.json"), "w", encoding="utf-8") as f:
                json.dump(summ, f, indent=2)

    def on_use(self, layer: str, prefix_hash: str):
        if not self.enabled: return
        now = self._now()
        key = (layer, prefix_hash)
        with self._lock:
            if key in self._last_use:
                dt = now - self._last_use[key]
                if dt > 0:
                    self._reuse_samples.append(dt)
                    self._ev(type="reuse", ts=now, layer=layer, prefix=prefix_hash, reuse_s=dt)
            self._last_use[key] = now

    def on_save(self, layer: str, prefix_hashes: List[str], pinned: bool, ttl_s: float):
        if not self.enabled: return
        now = self._now()
        with self._lock:
            self._counters["save"] += 1
            if pinned:
                self._counters["pin"] += len(prefix_hashes)
        self._ev(type="save", ts=now, layer=layer, prefixes=prefix_hashes, pinned=pinned, ttl_s=ttl_s)

    def on_load(self, layer: str, prefix_hashes: List[str], latency_ms: Optional[float], shadow_hit_flags: List[bool]):
        if not self.enabled: return
        now = self._now()
        with self._lock:
            self._counters["load"] += len(prefix_hashes)
            hits = sum(1 for b in shadow_hit_flags if b)
            self._counters["load_shadow_hit"] += hits
            self._counters["load_shadow_miss"] += (len(prefix_hashes) - hits)
            if latency_ms is not None:
                self._lat_load_ms.append(latency_ms)
        self._ev(type="load", ts=now, layer=layer, prefixes=prefix_hashes, shadow_hits=shadow_hit_flags, latency_ms=latency_ms)

# percentile helper
def _pct(v: List[float], p: int):
    if not v: return None
    vv = sorted(v); k = int((p/100.0)*(len(vv)-1))
    return vv[k]

_METRICS = _KiteMetrics()

# ---- Shadow index (layer,prefix)->expiry -----------------------------------

class _ShadowIndex:
    def __init__(self):
        self._lock = threading.Lock()
        self._expiry: Dict[Tuple[str, str], float] = {}

    def put(self, layer: str, prefix_hash: str, ttl_s: float, now: float):
        with self._lock:
            self._expiry[(layer, prefix_hash)] = now + ttl_s

    def hits(self, layer: str, prefix_hashes: List[str], now: float) -> List[bool]:
        out = []
        with self._lock:
            for h in prefix_hashes:
                exp = self._expiry.get((layer, h), 0.0)
                out.append(now <= exp)
        return out

_SHADOW = _ShadowIndex()

# ---- Utilities --------------------------------------------------------------

def _prefix_hash(token_ids: List[int]) -> str:
    # Stable short hash of prompt tokens
    m = hashlib.sha1()
    # Truncate extremely long prompts to reduce hashing cost
    if len(token_ids) > 8192:
        token_ids = token_ids[:4096] + token_ids[-4096:]
    m.update(bytes(",".join(map(str, token_ids)), "utf-8"))
    return m.hexdigest()[:16]

def _extract_prefixes(connector_metadata) -> List[str]:
    reqs = getattr(connector_metadata, "requests", None) or []
    out = []
    for req in reqs:
        token_ids = getattr(req, "token_ids", None) or getattr(req, "prompt_token_ids", None)
        if token_ids:
            out.append(_prefix_hash(token_ids))
    return out

# ---- Main Connector ---------------------------------------------------------

class KiteShadowConnectorV1(KVConnectorBase_V1):
    def __init__(self, kv_connector_extra_config: Optional[Dict[str, Any]] = None) -> None:
        try:
            from lmcache.integration.vllm.v1_connector import LMCacheConnectorV1  # type: ignore
        except Exception as e:
            raise RuntimeError("LMCache is required for KiteShadowConnectorV1. pip install lmcache") from e

        self._backend = LMCacheConnectorV1(kv_connector_extra_config=kv_connector_extra_config)

        cfg = kv_connector_extra_config or {}
        self._pin_on_save: bool = bool(cfg.get("pin_on_save", True))
        self._shadow_ttl_s: float = float(cfg.get("shadow_ttl_s", 0.75))
        self._engine_name: str = str(cfg.get("lmcache_engine_name", "vllm_v1"))
        self._warned_pin = False

    # Pass-throughs
    def build_connector_meta(self, scheduler_output):
        return self._backend.build_connector_meta(scheduler_output)

    def get_num_new_matched_tokens(self, request, num_computed_tokens: int) -> int:
        return self._backend.get_num_new_matched_tokens(request, num_computed_tokens)

    def update_state_after_alloc(self, *args, **kwargs):
        return self._backend.update_state_after_alloc(*args, **kwargs)

    # Load path: record shadow-hit flags + latency if available
    def start_load_kv(self, forward_context: "ForwardContext", connector_metadata):
        t0 = time.perf_counter()
        res = self._backend.start_load_kv(forward_context, connector_metadata)
        # Record re-use immediately
        prefixes = _extract_prefixes(connector_metadata)
        for p in prefixes:
            _METRICS.on_use(layer=str(getattr(forward_context, "current_layer", "unknown")), prefix_hash=p)
        # Estimate shadow hits
        layer = str(getattr(forward_context, "current_layer", "unknown"))
        now = time.monotonic()
        hit_flags = _SHADOW.hits(layer, prefixes, now)
        latency_ms = (time.perf_counter() - t0) * 1000.0
        _METRICS.on_load(layer=layer, prefix_hashes=prefixes, latency_ms=latency_ms, shadow_hit_flags=hit_flags)
        return res

    def wait_for_layer_load(self, *args, **kwargs):
        return self._backend.wait_for_layer_load(*args, **kwargs)

    # Save path: pin CPU shadow + record metrics
    def save_kv_layer(self, forward_context: "ForwardContext", connector_metadata, layer_name: str, kv_layer: Any):
        res = self._backend.save_kv_layer(forward_context, connector_metadata, layer_name, kv_layer)
        prefixes = _extract_prefixes(connector_metadata)
        pinned_ok = False

        if self._pin_on_save and prefixes:
            now = time.monotonic()
            for ph in prefixes:
                _SHADOW.put(layer_name, ph, self._shadow_ttl_s, now)
            # Try to pin using LMCache engine
            try:
                from lmcache.v1.cache_engine import LMCacheEngineBuilder  # type: ignore
                engine = LMCacheEngineBuilder.get(self._engine_name)
                for req in getattr(connector_metadata, "requests", []):
                    token_ids = getattr(req, "token_ids", None) or getattr(req, "prompt_token_ids", None)
                    if token_ids:
                        try:
                            engine.pin(prefix_tokens=token_ids, layer=layer_name, ttl_seconds=self._shadow_ttl_s)
                        except TypeError:
                            engine.pin(prefix_tokens=token_ids, ttl_seconds=self._shadow_ttl_s)
                pinned_ok = True
            except Exception:
                pinned_ok = False  # fail-open

        _METRICS.on_save(layer=layer_name, prefix_hashes=prefixes, pinned=pinned_ok, ttl_s=self._shadow_ttl_s)
        return res

    def wait_for_save(self, *args, **kwargs):
        out = self._backend.wait_for_save(*args, **kwargs)
        # periodic flush
        _METRICS.flush()
        return out
