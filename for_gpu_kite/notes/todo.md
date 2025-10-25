# 실행 체크리스트

- [ ] vLLM 페이지 메타데이터에 `loc` 상태 추가
- [ ] CPU shadow 핸들 및 pinned memory 풀 확보 (LMCache 연동 여부 결정)
- [ ] promote/evict/on_fault 경로에 Dual-Resident 정책 삽입
- [ ] 최근성 기반 LRU 정책 구현 및 메트릭 카운터 노출
- [ ] 프리페치 훅(InfiniGen 스타일) 프로토타입 작성
- [ ] CPU shadow 양자화(2-4bit) 모듈 및 fallback 플래그 추가
- [ ] 혼합 워크로드 트레이스 생성 및 부하 발생기 스크립트 작성
- [ ] 메트릭 파이프라인(NVML, PCIe, 지연) 구축 및 검증
- [ ] baseline vs KITE 초기 비교 실험 실행
- [ ] Ablation 스위치(예산, 양자화, 페이지 크기) 통합
