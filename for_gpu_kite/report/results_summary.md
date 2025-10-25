# Results Summary (초안)

> 현재는 준비 단계로, 아래 형식에 따라 실험 결과를 추가할 계획입니다.

## 1. Tail Latency 비교
- [ ] Baseline vs LMCache vs KITE-lite p50/p95/p99 (TTFT/E2E)
- [ ] Ablation (TTL, CPU pool, concurrency) 테이블

## 2. PCIe 전송량
- [ ] 세션별 TX/RX 총량 및 평균
- [ ] 시간대별 그래프 링크

## 3. GPU Util/전력
- [ ] 평균/최대 전력
- [ ] 메모리 사용률 요약

## 4. 주요 인사이트 (작성 예정)
- 예: KITE-lite가 long-heavy 워크로드에서 p99를 X% 감소

## 5. 참고 데이터
- NDJSON 경로:
  - `experiments/results/baseline_*.ndjson`
  - `experiments/results/lmcache_*.ndjson`
  - `experiments/results/kite_*.ndjson`
- NVML CSV:
  - `experiments/results/baseline_nvml_*.csv`
  - `experiments/results/lmcache_nvml_*.csv`
  - `experiments/results/kite_nvml_*.csv`
