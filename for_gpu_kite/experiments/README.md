# Experiments Overview

이 디렉터리는 KITE 평가를 위한 스크립트와 트레이스를 관리한다.

- `scripts/`: 벤치마크 실행 스크립트, 메트릭 수집 도구
- `traces/`: 요청 패턴(JSON)과 배치 구성 정의

## 우선 작업

1. `scripts/run_vllm_baseline.sh`: vLLM 기본 설정
2. `scripts/run_vllm_lmcache.sh`: LMCache 오프로딩 활성화
3. `scripts/run_vllm_kite.sh`: KITE-lite shadow 정책 적용
4. `bench_kite.py`: 혼합 트래픽 벤치마크 드라이버 (Makefile은 `tools/bench_kite.py` 사용)
5. `metrics_nvml.py`: NVML 기반 전력/PCIe/Util 수집기 (Makefile은 `tools/metrics_nvml.py` 사용)
6. `traces/pareto_mix.json`: 길이 혼합 트레이스 샘플

결과 데이터는 `experiments/results/` (추후 생성 예정) 혹은 사용자 지정 경로에 저장하고, 노트북 분석은 별도 `analysis/` 디렉터리에 배치할 계획이다.

> 전체 실험 파이프라인은 루트 `Makefile` 및 `tools/` 하위 스크립트로 통합되어 있으므로, 반복 실험은 Make 타깃(`make kite`, `make bench-kite`, `tools/run_ablation_ttl.sh` 등)을 사용하는 것을 권장한다.
