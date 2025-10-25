# KITE: Non-Exclusive KV Tiering

싱글 A100 환경에서 KV 캐시 thrash로 인해 tail latency와 PCIe 전송 비용이 튀어 오르는 문제를 해결하기 위한 프로젝트입니다. 핵심 아이디어는 GPU HBM과 CPU RAM 사이를 비-독점(non-exclusive)으로 운용하여, 1) 핫한 KV 페이지를 GPU와 CPU 양쪽에 동시에 상주시키고 2) 예측 기반으로 이중 상주 예산을 관리해 재전송 폭주를 줄이는 것입니다.

주요 산출물:

- `docs/`: 설계, 평가, 참고 문헌
- `experiments/`: 실험 스크립트, 트레이스 포맷, 메트릭 수집 계획
- `src/`: vLLM 및 LMCache 패치 프로토타입을 위한 코드 스켈레톤
- `notes/`: 실행 체크리스트와 논문 아웃라인

아래 문서들부터 읽어 나가면 됩니다.

## 빠른 시작

1. 의존성 설치  
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install "vllm>=0.10.0" "lmcache>=0.3.0" httpx nvidia-ml-py3
   ```
2. 경로 확인 및 사전 점검  
   ```bash
   make which-paths
   make doctor
   ```
3. 서버 실행  
   ```bash
   # baseline / lmcache / kite 중 하나
   make kite MODEL="Qwen/Qwen2.5-7B-Instruct" MAXLEN=65536 SHADOW_TTL=0.75 LMCACHE_SIZE=24.0
   ```
4. 부하 발생 및 수집  
   ```bash
   make bench-kite OUTDIR=results
   make nvml-kite OUTDIR=results
   ```

스크립트/Makefile은 `MODEL`, `MAXLEN`, `SHADOW_TTL`, `LMCACHE_SIZE`, `CONC`, `DUR` 등 환경변수를 통해 세부 설정을 조정할 수 있다.

## 계측 & 분석 도구

- `src/kite_runtime/kite_connector.py`: shadow hit / reuse-time / load latency를 `kite_kv_events.ndjson`, `kite_kv_summary.json`에 기록.
- 환경변수:
  ```bash
  export KITE_METRICS_ENABLE=true
  export KITE_METRICS_OUTDIR=$PWD/results
  export SHADOW_TTL=0.75
  ```
- 주요 툴:
  - `tools/run_ablation_ttl.sh`: TTL 값을 순회하며 서버→벤치→NVML 실행
  - `tools/compute_rar_and_reuse_cdf.py`: RAR(실측)과 reuse-time CDF 기반 RAR(예측) 계산
  - `tools/plot_ttl_vs_rar.py`: TTL–RAR 관계 그래프
  - `tools/plot_cdf.py`, `tools/summarize_ndjson.py`: latency CDF 및 요약 표 생성

## 문서 가이드

- `report/research_plan.md`: 가설·지표 정의·분석 절차 정리
- `report/action_plan.md`: 실행 체크리스트
- `report/status_review.md`: 현재 상태 및 부족한 부분
- `report/results_summary.md`: 실험 후 수치를 채워 넣는 템플릿
- `report/대화.md`: 대화 기록 요약

Makefile 기반 플로우를 사용하면 baseline → LMCache → KITE-lite 실행, TTL Ablation, RAR 분석까지 일괄 수행할 수 있다.
