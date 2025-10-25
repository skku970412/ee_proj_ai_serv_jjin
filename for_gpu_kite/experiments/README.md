# Experiments Overview

이 디렉터리는 KITE 평가를 위한 스크립트와 트레이스를 관리한다.

- `scripts/`: 벤치마크 실행 스크립트, 메트릭 수집 도구
- `traces/`: 요청 패턴(JSON)과 배치 구성 정의

## 우선 작업

1. `scripts/run_baseline.sh`: vLLM 기본 설정으로 혼합 워크로드 실행
2. `scripts/run_kite.sh`: KITE 패치 버전 실행, 이중 상주 예산/양자화 플래그 지원
3. `scripts/collect_metrics.py`: NVML, vLLM 로그, Prometheus exporter를 수집해 CSV/Parquet으로 정리
4. `traces/pareto_mix.json`: 길이 혼합 트레이스 샘플

결과 데이터는 `experiments/results/` (추후 생성 예정)에 저장하고, 노트북 분석은 별도 `analysis/` 디렉터리에 배치할 계획이다.
