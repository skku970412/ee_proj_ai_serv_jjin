# Action Plan (실행 항목)

## 1. 인프라 정리
- [ ] GPU 재부팅 또는 관리자 요청으로 메모리 중첩 해소
- [ ] `.venv` 사용법과 requirements 안내를 README에 명시
- [ ] 중복 배포물(`보급_zip/`, `보급.Zip`) 정리 및 필요 파일만 남기기

## 2. 실험 실행
- [ ] Baseline 서버 실행 (모델: Qwen2.5-7B 또는 8B class, max len 64k)
- [ ] LMCache + Baseline 실행 (CPU 오프로딩)
- [ ] KITE-lite (Shadow TTL) 실행
- [ ] 각 실험에서 `bench_kite.py`로 60s 혼합 워크로드 수행
- [ ] `metrics_nvml.py`로 전력/PCIe 로그 수집

## 3. Ablation & 확장
- [ ] TTL (0.0, 0.5, 0.75, 1.0s) 변화 실험
- [ ] CPU 풀 크기 (16GB, 24GB, 32GB) 변화
- [ ] 프리페치 패치 (필요시) & 비교
- [ ] Shadow 양자화 도입 검토

## 4. 분석 및 문서화
- [ ] 수집된 `.ndjson`, `.csv`에서 p50/p95/p99 및 PCIe 총량 계산
- [ ] Tail latency 그래프, PCIe 시계열 제작
- [ ] 문서(`docs/evaluation_plan.md`, `notes/todo.md`) 업데이트
- [ ] `report/results_summary.md` 작성 (결과 테이블/차트 링크)

## 5. 버전 관리 & 배포
- [ ] 필요 항목 `.gitignore` 보강
- [ ] 정리된 파일만 커밋
- [ ] GitHub push 후 결과 공유
- [ ] PAT 폐기 및 새 토큰 사용
