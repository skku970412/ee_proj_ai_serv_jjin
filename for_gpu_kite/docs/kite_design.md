# KITE 설계 개요

## 1. 문제 정의와 목표

- 싱글 A100 서버에서 긴 컨텍스트 혼합 워크로드를 서빙할 때 KV 캐시 thrash로 인한 PCIe 폭주, tail latency(p99) 상승, 처리량 저하가 발생한다.
- 기존 오프로딩(vLLM+LMCache, InfiniGen)은 데이터 이동 자체를 줄이지 못해 eviction 후 재전송이 반복된다.
- KITE는 KV 캐시를 GPU HBM과 CPU RAM 사이에서 비-독점(non-exclusive)으로 운용하여 재전송 빈도를 본질적으로 줄인다.

## 2. 연구 기여

1. Non-Exclusive KV Tiering  
   - 승격된 KV 페이지의 CPU 사본을 일정 기간 유지(shadow)하고, eviction 이후 재사용 시 CPU 사본에서 즉시 복원한다.  
   - KV 데이터는 생성 이후 불변이므로 복제에 따른 일관성 비용이 사실상 없다.
2. 이중 상주 예측 정책  
   - 최근성, 프리픽스 비중, 직전 스텝의 attention 요약 통계를 활용해 어떤 페이지를 BOTH 상태로 유지할지 결정한다.  
   - InfiniGen의 선제 프리페치 효과와 결합할 수 있도록 설계한다.
3. CPU-shadow 압축 및 양자화  
   - CPU 측 사본을 2-4bit로 저장하고 복원 시 on-the-fly 디코딩하여 CPU 메모리와 PCIe 대역을 절감한다.
4. 오픈 서빙 스택 연동  
   - vLLM PagedAttention 페이지 테이블을 확장해 loc in {GPU, CPU, BOTH} 상태를 추적하고 LMCache 혹은 pinned memory 풀을 백엔드로 사용한다.

## 3. 시스템 아키텍처

### Control Plane

- KiteScheduler: GPU HBM의 이중 상주 예산을 관리하고 요청별 KV 재참조 확률을 경량 평가한다.
- Policy Hooks: promote, prefetch, evict 시점에 shadow 유지 여부를 결정하는 훅을 제공한다.

### Data Plane (vLLM Patch)

- 페이지 메타: `(req_id, layer_id, block_id) -> loc`  
- `txn_migrate`: GPU 승격 시 CPU 사본을 임시 유지하고 promote 완료 후 loc을 BOTH로 전환한다.  
- `evict`: BOTH 상태는 CPU 사본을 유지한 채 GPU 메모리만 해제하고 loc을 CPU_ONLY로 내린다.  
- `on_fault`: CPU_ONLY 페이지는 pinned memory에서 cudaMemcpyAsync로 복원하며 멀티 스트림으로 파이프라인한다.

### 옵션 컴포넌트

- CPU-shadow 양자화 모듈: INT8 -> 2bit 선택 가능.  
- InfiniGen 스타일 프리페치를 부분 적용해 필수 KV만 선제 이동.

## 4. 구현 계획

1. 환경 준비: CUDA 12.x, 최신 드라이버, A100 40/80GB, 호스트 RAM 128GB 이상, vLLM 0.6+, LMCache 선택 설치.
2. vLLM 수정: `BlockManager`와 `PagedKVCache`에 loc 필드와 CPU shadow 핸들을 추가한다.
3. 정책 삽입: allocate, promote, evict, on_fault 경로에 이중 상주 판단 로직을 넣고 최근성 기반 LRU부터 구현한다.
4. CPU 저장소: LMCache 백엔드를 활용하거나 별도 pinned memory 풀을 구성한다.
5. 양자화 옵션: 실패 시 disable 플래그로 우회할 수 있도록 모듈화한다.
6. 메트릭 계측: NVML, vLLM 내부 카운터, PCIe 전송량, fault 복원 지연, GPU hit rate를 기록한다.
7. 신뢰성: 상태 전이를 CAS 혹은 락으로 보호하고 NUMA 바인딩 및 페이지 크기(16/32/64KB) 튜닝을 병행한다.

## 5. 평가 계획

- 워크로드: 길이 혼합(0.5-2k, 8-16k, 64-128k), 대화형/요약/prefix 공유 시나리오, Llama-3.1-8B 128k 모델.
- 비교 대상: vLLM 기본, vLLM+LMCache, InfiniGen 재현 버전, KITE.
- 지표: token/s 처리량, TTFT, p50/p95/p99 latency, 누적 PCIe 바이트, fault 복원 시간, GPU hit rate, SLO 준수율(오버프로비전 1.2x/1.5x/2x).
- Ablation: 이중 상주 예산(0-30%), 예측 힌트 조합, CPU shadow 정밀도(FP16/INT8/2bit), 페이지 크기, 프리페치 윈도.

## 6. 위험 요소와 완화 전략

- PCIe 대역 병목: 프리페치와 이중 상주 유지 정책으로 전송 건수를 줄이고, 필요 시 양자화로 데이터량을 줄인다.
- CPU 메모리 압박: shadow 만료 정책과 LRU로 누수를 방지하고, 양자화된 표현을 기본값으로 사용한다.
- 엔진 적합성: vLLM 내부 API 변경 가능성에 대비해 패치 범위를 BlockManager, PageTable 수준으로 제한한다.

## 7. 관련 연구

- NOMAD (OSDI 2024): Non-exclusive memory tiering, transactional migration.  
- InfiniGen: KV cache prefetch 및 CPU 중심 오프로딩.  
- Llumnix, VTC: LLM 서빙 스케줄링.  
- S-LoRA, dLoRA: LoRA 동시 서빙.  
- Sabre: 스냅샷 압축/복구 최적화.

## 8. 다음 단계

1. 페이지 메타데이터 확장 및 기본 LRU 정책 구현.  
2. LMCache 연동 혹은 pinned memory 풀 구성.  
3. 실험 스크립트 초안 작성 및 메트릭 파이프라인 구축.  
4. 128k 컨텍스트 워크로드로 baseline vs KITE 초기 비교.
