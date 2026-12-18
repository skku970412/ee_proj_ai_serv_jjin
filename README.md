# 번호판 인식 워커와 KITE 실험 코드

서로 독립적으로 실행하는 두 프로젝트를 한 저장소에 보관합니다. 번호판 인식은 이미지 처리와 저장소 연동을, KITE는 LLM 추론 중 KV 캐시의 이동 비용을 다룹니다.

## 1. 작업에 맞는 디렉터리 선택

| 하려는 작업 | 시작 위치 | 필요한 외부 자원 |
| --- | --- | --- |
| 업로드된 번호판 이미지 처리 | [paddle_plate_service](paddle_plate_service/) | YOLO 가중치, OCR 의존성, 테스트 스토리지 |
| KV 캐시 정책 비교 | [for_gpu_kite](for_gpu_kite/) | NVIDIA GPU, vLLM, LMCache와 벤치마크용 모델 |

각 디렉터리의 실행 환경은 독립적입니다. 한쪽의 설치나 실행 결과를 다른 쪽에서 요구하지 않습니다.

## 2. 번호판 처리 경로

[모델 코드](paddle_plate_service/app/model.py)는 번호판 영역을 검출하고 OCR을 적용합니다. [스토리지 워커](paddle_plate_service/tools/storage_infer.py)는 업로드된 이미지를 처리하고 결과를 외부 스토리지에 기록합니다.

- [의존성 목록](paddle_plate_service/requirements.txt)과 [실행 스크립트](paddle_plate_service/scripts/run_storage_infer.sh)를 먼저 확인하세요.
- 이 디렉터리에는 모델 가중치와 API 진입점이 포함되지 않습니다. 예제 이미지와 독립적인 API가 필요하면 [번호판 인식 서비스](https://github.com/skku970412/final_AI_plate_jj)를 참고하세요.
- 워커는 처리한 파일을 이동하므로 테스트할 때는 별도 입력 경로와 복사본을 사용합니다.

한 장의 이미지를 처리할 때는 **입력 객체 → 검출 영역 → OCR 문자열 → 결과 객체** 순으로 확인합니다. 파일을 처리한 뒤에만 결과가 사라진다면 성공·실패 경로로 원본이 이동했는지 확인하세요.

## 3. KV 캐시 정책 실험

[설계 문서](for_gpu_kite/docs/kite_design.md)와 [실험 안내](for_gpu_kite/experiments/README.md)에서 GPU·CPU 메모리에 KV 페이지를 중복 보관하는 정책을 설명합니다. 경로와 런타임 확인은 아래 명령으로 시작합니다.

```sh
cd for_gpu_kite
export SCRIPTS_DIR="$PWD/experiments/scripts"
make which-paths
make doctor
```

[Makefile](for_gpu_kite/Makefile)에서 기본 vLLM, LMCache, KITE 세 설정의 실행 대상을 비교할 수 있습니다.

기본 vLLM과 LMCache, KITE를 같은 입력으로 실행해야 정책 차이를 분리할 수 있습니다. [실험 도구](for_gpu_kite/tools/)로 응답 지연과 전송량을 수집한 뒤 비교합니다.
