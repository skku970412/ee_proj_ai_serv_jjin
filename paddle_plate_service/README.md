# PaddleOCR License Plate Service

YOLOv8 탐지 + PaddleOCR 인식으로 번호판을 추론하는 FastAPI 서비스입니다. 기존 프로젝트를 건드리지 않고 독립 실행할 수 있는 최소 구조입니다.

## 구조

```
paddle_plate_service/
├── app/               # FastAPI + 모델 로직
├── models/license_plate/best.pt  # YOLO 가중치
├── samples/           # 예제 이미지
├── requirements.txt
└── sample_infer.py    # 단일 이미지 추론 스크립트
```

추가 스크립트
- `tools/storage_infer.py`: GCS `uploads/`를 폴링해 새 이미지가 생기면 로컬 모델로 추론 → `plate_num/<파일>.txt` 저장 → bbox 크롭을 `cropped_img/`에 저장 → bbox/plate 텍스트가 그려진 이미지를 `finded_img/`에 저장 → `processed/` 또는 `failed/`로 이동 → (성공 시) Firebase Realtime DB `plate-detected-now/`에 `{plate, timestamp}` 푸시.
- `scripts/run_storage_infer.sh`: venv 활성화, 기본 env 세팅 후 `storage_infer` 실행. `storage_key/*.json` 중 첫 키를 자동 사용.

## 설치

```bash
cd /home/work/llama_young/paddle_plate_service
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 실행

```bash
source venv/bin/activate
PYTHONPATH=. uvicorn app.main:app --host 0.0.0.0 --port 8010
```

## 단일 이미지 추론

```bash
source venv/bin/activate
PYTHONPATH=. python sample_infer.py samples/example2.jpg
```

출력에 번호판 텍스트, bbox, 처리 시간 등이 JSON 형태로 표시됩니다.

### 샘플 추론 결과

- `samples/example.jpg` → plate `00둥0202`, bbox `[486,1748,2194,2595]`, 총 3.18s
- `samples/example2.jpg` → plate `30무7575`, bbox `[1933,1707,2167,1810]`, 총 2.31s

## bbox 크롭 + 수평 보정 + OCR 결과 저장 (v1)

샘플 이미지를 대상으로 YOLO bbox를 크롭하고, 엣지 기반 사각형 추정으로 번호판을 수평 보정한 뒤 OCR까지 돌려 결과 이미지를 저장합니다.

```bash
source venv/bin/activate
PYTHONPATH=. python generate_bbox_v1.py
```

결과 폴더 구조:

- `outputs/bbox_v1/crops/` : YOLO bbox로 잘라낸 원본 크롭
- `outputs/bbox_v1/rectified/` : 사각형 추정으로 평행하게 보정한 번호판
- `outputs/bbox_v1/viz/` : 보정 이미지 위에 OCR 결과 텍스트를 그린 시각화

현재 샘플 기준 생성 파일 예시:

- `outputs/bbox_v1/rectified/example_rectified.jpg` (plate≈`03두2902`)
- `outputs/bbox_v1/rectified/example2_rectified.jpg` (plate 추론 실패 시 기본 라벨 `plate`)

## 스토리지 업로드 감시 + 추론 + Firebase 기록

필수 준비
- `storage_key/`에 서비스 계정 JSON 배치 (없으면 `GOOGLE_APPLICATION_CREDENTIALS` 직접 지정)
- 기본 버킷/프리픽스: `plate-detection-b7ac6.firebasestorage.app` / `uploads/`

실행

```bash
./scripts/run_storage_infer.sh
```

동작
- 새 객체 발견 → 추론 → `plate_num/<파일명>.txt` 저장, bbox 크롭 `cropped_img/`, bbox+plate 텍스트를 그린 이미지 `finded_img/` 저장 → GCS `processed/`(또는 실패 시 `failed/`)로 이동.
- 성공 시 Firebase Realtime DB `plate-detected-now/`에 `{ "plate": "...", "timestamp": <epoch> }` 형태로 push (기본 DB URL: `https://plate-detection-b7ac6-default-rtdb.firebaseio.com`).

환경변수(선택)
- `BUCKET_NAME` `UPLOAD_PREFIX` `PROCESSED_PREFIX` `FAILED_PREFIX` `POLL_INTERVAL`
- `DETECTION_CONF` (기본 0.2로 스크립트에서 설정)
- `FIREBASE_DB_URL` (기본 `https://plate-detection-b7ac6-default-rtdb.firebaseio.com`)
- `PLATE_OUTPUT_DIR` (기본 `plate_num`)
- `FINDED_IMG_DIR` (기본 `finded_img`)
- `CROPPED_IMG_DIR` (기본 `cropped_img`)
