# Research Plan (Hypotheses · Metrics · Analysis)

## 1. Research Questions & Hypotheses
- **RQ1 (Tail 안정성)**: 혼합 길이 워크로드에서 비-독점 shadow가 tail latency(p99)를 줄이는가?  
  **H1**: KITE-lite는 baseline 대비 E2E/TTFT p99를 15–30% 이상 감소시킨다.
- **RQ2 (원인 규명)**: tail 감소가 PCIe 재전송 감소로 인한 것인가?  
  **H2**: 누적 PCIe TX/RX 바이트와 KV reload 횟수가 유의하게 감소한다.
- **RQ3 (TTL 감도)**: Shadow TTL 값이 RAR(Shadow Hit Ratio)과 성능에 어떤 영향을 주는가?  
  **H3**: RAR(실측)이 reuse-time CDF F(TTL)에 근접하며, TTL이 reuse-time 상위 분위에 위치할 때 효과가 최대다.
- **RQ4 (일반성)**: 모델·워크로드 변화에도 개선이 유지되는가?  
  **H4**: Qwen2.5-7B-Instruct와 Llama-3.1-8B(128K)에서 동일한 경향이 관찰된다.

## 2. Metrics & Instrumentation
| 지표 | 수집 방법 | 목적 |
|------|----------|------|
| TTFT/E2E p50/p95/p99, TSF(p99/p50) | `tools/bench_kite.py` NDJSON, vLLM `/metrics` | Tail 안정성 |
| PCIe TX/RX (KB/s, 누적) | `tools/metrics_nvml.py`, `nvidia-smi dmon` 교차검증 | 재전송 감소 |
| Shadow hit/miss, reload count | `kite_kv_events.ndjson` | 원인 분석 |
| RAR vs F(TTL) | `tools/compute_rar_and_reuse_cdf.py`, `plot_ttl_vs_rar.py` | 메커니즘 검증 |
| Reuse-time 샘플 | `kite_kv_events.ndjson` → ECDF | TTL 적합성 평가 |

## 3. Experimental Controls
- **세션**: Baseline, LMCache, KITE-lite (동일 모델/파라미터)
- **환경**: 단독 A100 40GB, 동일 드라이버/클럭, GPU 초기화 후 실행
- **트레이스**: 동일 시드/순서로 60초 이상; 워밍업 10초 제외
- **반복**: 각 조합 n ≥ 5, 부트스트랩 95% CI

## 4. Independent Variables
- Shadow TTL: {0.0, 0.25, 0.5, 0.75, 1.0, 1.5} (초)
- CPU shadow pool: {16, 24, 32} GB
- 메모리 압박: 1.0×, 1.2×, 1.5× (prefill 배치 조절)
- 워크로드 믹스: LONG:MED:SHORT = {1:3:6, 1:7:12, 2:7:12}
- Concurrency: {8, 12, 16}
- 모델: Qwen/Qwen2.5-7B-Instruct, Llama-3.1-8B-Instruct-128K

## 5. Analysis Workflow
1. NDJSON → `tools/summarize_ndjson.py`, `tools/plot_cdf.py`로 요약 및 CDF
2. NVML CSV → `tools/align_pcie_latency.py`로 시계열 정렬
3. `kite_kv_events.ndjson` → `tools/compute_rar_and_reuse_cdf.py`로 RAR/ECDF 산출
4. `plot_ttl_vs_rar.py`로 TTL–RAR 관계 시각화
5. 통계: Mann-Whitney U (p99 비교), 부트스트랩 CI, 상대 개선률 계산

## 6. Success Criteria
- p99 감소 ≥ 15% (Baseline 대비), PCIe 누적 바이트 감소, shadow hit 증가
- RAR(실측)과 F(TTL)가 ±5%p 이내로 일치
- 모델/워크로드 변화에도 개선 방향 유지

## 7. Deliverables
- `latency_cdf.png`, `ttl_vs_rar.png`, `rar_by_ttl.csv`
- `kite_kv_events.ndjson`, `kite_kv_summary.json` (부록)
- `nvml_*.csv`, `baseline/lmcache/kite.ndjson`

## 8. Follow-ups
- Shadow 양자화(2–4bit) 실험
- 프리페치(InfiniGen 스타일) 결합 시나리오
- Multi-node/MIG 환경 적용 가능성 평가
