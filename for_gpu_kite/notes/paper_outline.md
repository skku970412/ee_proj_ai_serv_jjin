# OSDI 논문 뼈대

1. **Introduction**
   - 싱글 A100에서 긴 컨텍스트 혼합 트래픽 실측
   - KV 캐시 오프로딩으로 인한 thrash와 tail latency 폭주 사례
   - KITE의 비-독점 KV tiering 개요와 기여 요약
2. **Background and Motivation**
   - vLLM PagedAttention과 오프로딩 한계
   - InfiniGen, LMCache, 기타 tiering 접근의 재전송 문제
   - NOMAD의 비-독점 메모리 모델에서 얻은 영감
3. **Design**
   - Dual-Resident 페이지 상태 머신 (GPU, CPU, BOTH)
   - KiteScheduler 정책: 예산 관리, 재참조 예측, shadow 만료
   - CPU shadow 양자화 및 복원 파이프라인
4. **Implementation**
   - vLLM BlockManager, PagedKVCache 패치 포인트
   - LMCache 백엔드 통합과 pinned memory 풀
   - DMA 경로, 멀티 스트림 파이프라인, 동시성 제어
5. **Evaluation**
   - 실험 세팅, 워크로드, 비교 대상
   - Tail latency, PCIe 전송량, 처리량 결과
   - Ablation (예산, 예측 힌트, 양자화, 페이지 크기)
6. **Related Work**
   - NOMAD, InfiniGen, Llumnix, VTC, S-LoRA, dLoRA, Sabre 등
7. **Discussion**
   - 멀티 GPU/멀티 노드 확장, H100/H200 적용 시나리오
   - 에너지 효율, 비용 모델, 운영 고려 사항
8. **Conclusion**
   - 핵심 결과 요약 및 향후 연구 방향
