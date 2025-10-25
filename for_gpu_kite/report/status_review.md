# 현재 상태 점검 (2025-10-26 기준)

## 폴더 구성 요약
- `README.md`: 전체 개요 및 빠른 시작
- `docs/`: 설계(`kite_design.md`), 평가 계획(`evaluation_plan.md`), 참고 문헌
- `experiments/`: 서버 실행 스크립트, 벤치마크, NVML 수집기
- `notes/`: 체크리스트(`todo.md`), 논문 뼈대(`paper_outline.md`)
- `src/`: `kite_connector.py` (KITE-lite 동적 커넥터)
- `보급.Zip`, `보급_zip/`: 이전 배포물(중복 파일 포함, 정리 필요)

## 부족한/보완이 필요한 점
- **실제 모델/실험 결과 부재**: 로그(`*.ndjson`, `nvml.csv`)가 아직 없음.
- **.venv 관리 미반영**: 가상환경 생성 후 README 반영 필요.
- **보급_zip 중복 파일**: `src/kite_connector.py`와 동일 코드가 중복. 정리 필요.
- **GPU 상태 이상**: 현재 GPU 메모리가 프로세스 없이 37GB 점유. 재부팅 또는 관리자 조치 필요.
- **실험 파라미터/스크립트 설명 미완성**: Ablation, TTL 조정 가이드가 README에 간단히만 기재됨.
- **보고서 템플릿 없음**: 실험 결과를 기록할 형식 마련 필요.
- **추가 자동화 미구현**: 실험 반복을 위한 `Makefile`이나 파이프라인 없음.
- **보안**: PAT가 과거에 평문으로 기록되었으므로 즉시 폐기 필요.

## 앞으로 해야 할 일
1. **GPU 리소스 초기화**
   - 관리자 도움으로 GPU 리셋 또는 재부팅
2. **실험 환경 정리**
   - `.venv` 사용 안내 추가
   - 중복 파일(`보급_zip`) 정리
3. **실험 실행**
   - `experiments/scripts/run_vllm_baseline.sh` 등으로 baseline/LMCache/KITE-lite 실행
   - `bench_kite.py`, `metrics_nvml.py`로 결과 수집
4. **Ablation 설계**
   - `SHADOW_TTL`, CPU pool, 프리페치 등 파라미터 변경 실험
5. **결과 정리**
   - 수집된 결과를 `report/` 아래에 반영
   - p50/p95/p99, PCIe 전송량 그래프 작성
6. **문서 업데이트**
   - README에 실험 재현 절차 및 환경 세팅 보완
   - Notes/Docs에 결과 요약 및 차트 추가
7. **보안 조치**
   - 기존 PAT 폐기 및 새 토큰 발급
