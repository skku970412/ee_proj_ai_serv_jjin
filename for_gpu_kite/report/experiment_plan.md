# Experiment Plan (상세)

## A. 환경
- GPU: A100 40GB (단독 사용 전제, GPU 메모리 정리 필요)
- CPU/RAM: 최소 128GB
- OS: CUDA 12.x 드라이버 환경
- Python: `.venv` + `vllm`, `lmcache`, `httpx`, `nvidia-ml-py3`
- 모델: `Qwen/Qwen2.5-7B-Instruct` (64K+ 컨텍스트) 또는 `Llama-3.1-8B-Instruct`

## B. 실험 세션
| 세션 | 설명 | 실행 스크립트 | 주요 변수 |
|------|------|---------------|-----------|
| Baseline | vLLM 기본 | `run_vllm_baseline.sh` | `MODEL`, `MAXLEN`, `PORT` |
| LMCache | CPU 오프로딩 | `run_vllm_lmcache.sh` | `LMCACHE_MAX_LOCAL_CPU_SIZE` |
| KITE-lite | Shadow TTL 정책 | `run_vllm_kite.sh` | `SHADOW_TTL`, CPU pool |

각 세션은 `bench_kite.py` + `metrics_nvml.py`로 60초 이상 부하를 주고 메트릭 기록.

## C. 워크로드 설정
- 컨텍스트 길이: short=2K, medium=8K, long=48K
- 비율: `mix="12:short,7:medium,1:long"`
- concurrency: 8 (초기), 이후 12/16으로 확장
- 응답 토큰: `max_tokens=512`, temperature=0.6
- `bench_kite.py` 출력: `results/<session>_<timestamp>.ndjson`
- `metrics_nvml.py` 출력: `results/<session>_nvml.csv`

## D. 측정 지표
- TTFT/E2E p50/p95/p99
- throughput (requests/s, tokens/s)
- PCIe TX/RX 누적량
- GPU 메모리 사용량, 전력 (평균/최대)
- shadow hit/miss (추가 로깅 필요 시 커넥터 수정)

## E. Ablation 계획
1. **Shadow TTL**: 0.0(Disable), 0.5, 0.75(default), 1.0
2. **CPU Pool**: 16GB, 24GB, 32GB
3. **Concurrency**: 8, 12, 16
4. **Long ratio**: 10%, 20%, 40%

각 조합은 최소 2회 반복하여 평균/표준편차 기록.

## F. 분석 워크플로우
1. NDJSON → 파이썬 노트북/스크립트로 집계
2. TTFT/E2E 히스토그램 및 CDF 생성
3. PCIe CSV → 시간대별 그래프, 총량 계산
4. 각 실험 대비 Baseline 개선률 계산
5. `report/results_summary.md`에 표/그래프 링크 추가
