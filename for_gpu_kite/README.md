# KITE: Non-Exclusive KV Tiering

싱글 A100 환경에서 KV 캐시 thrash로 인해 tail latency와 PCIe 전송 비용이 튀어 오르는 문제를 해결하기 위한 프로젝트입니다. 핵심 아이디어는 GPU HBM과 CPU RAM 사이를 비-독점(non-exclusive)으로 운용하여, 1) 핫한 KV 페이지를 GPU와 CPU 양쪽에 동시에 상주시키고 2) 예측 기반으로 이중 상주 예산을 관리해 재전송 폭주를 줄이는 것입니다.

주요 산출물:

- `docs/`: 설계, 평가, 참고 문헌
- `experiments/`: 실험 스크립트, 트레이스 포맷, 메트릭 수집 계획
- `src/`: vLLM 및 LMCache 패치 프로토타입을 위한 코드 스켈레톤
- `notes/`: 실행 체크리스트와 논문 아웃라인

아래 문서들부터 읽어 나가면 됩니다.
