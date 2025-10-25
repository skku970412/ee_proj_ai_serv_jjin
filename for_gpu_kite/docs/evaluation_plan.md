# 평가 계획

## 워크로드 구성

- 길이 분포: 0.5-2k (대화형), 8-16k (요약/분석), 64-128k (긴 리포트)를 Pareto 혼합.
- 패턴: 
  - 유형 A: Prompt-Response 반복 (짧고 빈번)  
  - 유형 B: Long-form 요약 (매우 긴 컨텍스트)  
  - 유형 C: Prefix 공유 (동일 프롬프트, 여러 후보)
- 모델: `meta-llama/Llama-3.1-8B-Instruct` 128k, 대체로 7-9B 롱컨텍스트 모델을 병행.

## 비교 대상

1. vLLM 기본 (PagedAttention, 오프로딩 없음)  
2. vLLM + LMCache (오프로딩만)  
3. InfiniGen 재현 버전 (프리페치 중심)  
4. KITE (이중 상주 + 프리페치 + 양자화 옵션)

## 측정 지표

- 처리량: 토큰/초, 작업별 완료율
- 지연: TTFT, p50/p95/p99, tail SLO 위반율
- 데이터 이동: 누적 PCIe 전송 바이트, fault 복원 평균/최대 지연
- 메모리 이용: GPU hit rate, CPU shadow 비율, 이중 상주 예산 사용률
- 시스템 리소스: GPU util, 전력 (NVML), CPU 사용률, pinned memory 사용량

## 실험 시나리오

- 기본: GPU 메모리 사용률 1.0x (정상)  
- 과구독: 1.2x / 1.5x / 2.0x로 배치 크기와 컨텍스트 길이를 늘려 SLO 붕괴 시점을 관찰  
- 혼합 트레이스: 실제 트래픽을 모사한 JSON 리플레이, 요청 도착 Poisson + Burst

## Ablation 계획

- 이중 상주 예산: 0%, 10%, 20%, 30% of HBM
- 예측 힌트: 최근성 단독 vs 프리픽스 보정 vs attention 요약 추가
- CPU shadow 정밀도: FP16, INT8, 4bit, 2bit
- 페이지 크기: 16KB, 32KB, 64KB
- 프리페치 창: 0 (비활성), 1 (즉시 다음 레이어), 2 (두 스텝 앞)

## 데이터 수집 도구

- vLLM 내부 카운터 + 커스텀 telemetry 노출 (Prometheus exporter, JSON 로그)
- PCIe 트래픽: `nvidia-smi dmon`, NVML API 샘플링
- 전력 측정: NVML `nvmlDeviceGetPowerUsage`
- 지연 측정: 서빙 레이어에서 per-request metrics export

## 분석

- tail latency와 PCIe 전송량의 상관 관계 분석
- baseline 대비 성능 향상률(%) 및 전력 효율(토큰/줄)
- shadow 양자화가 정확도/품질에 미치는 영향 (샘플링 기반 BLEU/ROUGE/LLM-as-judge)
