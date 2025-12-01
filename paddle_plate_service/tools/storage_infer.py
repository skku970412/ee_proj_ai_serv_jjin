from __future__ import annotations

import logging
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Set

import firebase_admin
import cv2
from firebase_admin import credentials, db
from google.cloud import storage

# Allow running as a standalone script without setting PYTHONPATH manually.
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app.model import PlateRecognizer  # noqa: E402
from app.utils import decode_image  # noqa: E402


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)


@dataclass(frozen=True)
class Config:
    bucket_name: str = os.getenv("BUCKET_NAME", "plate-detection-b7ac6.firebasestorage.app")
    prefix: str = os.getenv("UPLOAD_PREFIX", "uploads/")
    processed_prefix: str = os.getenv("PROCESSED_PREFIX", "processed/")
    failed_prefix: str = os.getenv("FAILED_PREFIX", "failed/")
    poll_interval: float = float(os.getenv("POLL_INTERVAL", "5"))
    output_dir: str = os.getenv("PLATE_OUTPUT_DIR", "plate_num")
    finded_img_dir: str = os.getenv("FINDED_IMG_DIR", "finded_img")
    cropped_img_dir: str = os.getenv("CROPPED_IMG_DIR", "cropped_img")
    firebase_db_url: str = os.getenv(
        "FIREBASE_DB_URL", "https://plate-detection-b7ac6-default-rtdb.firebaseio.com"
    )


def _ensure_credentials() -> None:
    env_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if env_path and Path(env_path).exists():
        return

    # Auto-pick a key under storage_key/*.json when not exported.
    storage_dir = Path(ROOT_DIR) / "storage_key"
    if storage_dir.exists():
        json_keys = sorted(storage_dir.glob("*.json"))
        if json_keys:
            key_path = json_keys[0].resolve()
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(key_path)
            logging.info("GOOGLE_APPLICATION_CREDENTIALS set to %s", key_path)
            return

    raise EnvironmentError("GOOGLE_APPLICATION_CREDENTIALS is not set and no key found under storage_key/")


def _move_blob(client: storage.Client, cfg: Config, name: str, dest_prefix: str) -> None:
    bucket = client.bucket(cfg.bucket_name)
    src_blob = bucket.blob(name)
    if not src_blob.exists():
        logging.warning("source blob missing when moving: %s", name)
        return
    dst_name = f"{dest_prefix.rstrip('/')}/{os.path.basename(name)}"
    bucket.copy_blob(src_blob, bucket, new_name=dst_name)
    src_blob.delete()
    logging.info("moved to %s: %s", dest_prefix, dst_name)


def _save_annotated_image(cfg: Config, name: str, data: bytes, result: dict, plate_text: str) -> None:
    if not plate_text:
        return
    try:
        rgb = decode_image(data)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        bbox = result.get("bbox")
        if not bbox or len(bbox) != 4:
            logging.info("bbox missing for %s; skip annotated image", name)
            return
        x1, y1, x2, y2 = map(int, bbox)
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(0, min(x2, w - 1))
        y2 = max(0, min(y2, h - 1))
        if x1 >= x2 or y1 >= y2:
            logging.info("invalid bbox for %s; skip annotated image", name)
            return

        cv2.rectangle(bgr, (x1, y1), (x2, y2), (0, 200, 0), 2)
        cv2.putText(
            bgr,
            plate_text,
            (x1, max(0, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 200, 0),
            2,
            cv2.LINE_AA,
        )

        out_dir = Path(cfg.finded_img_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / Path(name).name
        cv2.imwrite(str(out_path), bgr)
        logging.info("saved annotated image to %s", out_path)
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("failed to save annotated image for %s: %s", name, exc)


def _save_crop_image(cfg: Config, name: str, data: bytes, result: dict) -> None:
    """Save the detected bbox crop for debugging."""
    try:
        bbox = result.get("bbox")
        if not bbox or len(bbox) != 4:
            logging.info("bbox missing for %s; skip crop", name)
            return
        rgb = decode_image(data)
        h, w = rgb.shape[:2]
        x1, y1, x2, y2 = map(int, bbox)
        x1 = max(0, min(x1, w - 1))
        y1 = max(0, min(y1, h - 1))
        x2 = max(x1 + 1, min(x2, w))
        y2 = max(y1 + 1, min(y2, h))
        crop = rgb[y1:y2, x1:x2]
        out_dir = Path(cfg.cropped_img_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / Path(name).name
        cv2.imwrite(str(out_path), cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
        logging.info("saved crop image to %s", out_path)
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("failed to save crop for %s: %s", name, exc)


def _init_firebase(cfg: Config):
    """Initialize Firebase Admin and return DB reference if enabled."""
    if not cfg.firebase_db_url:
        return None
    cred_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not cred_path or not Path(cred_path).exists():
        logging.warning("Firebase disabled: GOOGLE_APPLICATION_CREDENTIALS missing")
        return None
    if not firebase_admin._apps:  # type: ignore[attr-defined]
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred, {"databaseURL": cfg.firebase_db_url})
    return db.reference("plate-detected-now")


def _push_firebase(fb_ref: Optional[db.Reference], plate: str, status: str, error: str | None = None) -> None:
    if not fb_ref:
        return
    payload = {"plate": plate, "status": status, "timestamp": int(time.time())}
    if error:
        payload["error"] = error
    fb_ref.push(payload)
    logging.info("pushed to firebase: %s", payload)


def process_blob(
    recognizer: PlateRecognizer,
    client: storage.Client,
    cfg: Config,
    name: str,
    fb_ref: Optional[db.Reference],
) -> None:
    bucket = client.bucket(cfg.bucket_name)
    blob = bucket.blob(name)
    if not blob.exists():
        logging.warning("blob disappeared: %s", name)
        return

    plate_text = ""
    move_prefix = cfg.processed_prefix
    error_msg: str | None = None

    data = blob.download_as_bytes()
    logging.info("running inference for %s (%d bytes)", name, len(data))
    try:
        result = recognizer.predict(data)
        logging.info(
            "plate=%s score=%s bbox=%s timing=%s",
            result.get("plate"),
            result.get("score"),
            result.get("bbox"),
            result.get("timing"),
        )
        plate_text = result.get("plate") or ""
        if plate_text:
            _push_firebase(fb_ref, plate_text, status="success")
        else:
            _push_firebase(fb_ref, plate_text, status="empty_plate")
        _save_crop_image(cfg, name, data, result)
        _save_annotated_image(cfg, name, data, result, plate_text)
    except Exception as exc:  # pylint: disable=broad-except
        error_msg = str(exc)
        move_prefix = cfg.failed_prefix or cfg.processed_prefix
        _push_firebase(fb_ref, "", status="error", error=error_msg)
        logging.exception("inference failed for %s: %s", name, exc)

    os.makedirs(cfg.output_dir, exist_ok=True)
    stem, _ = os.path.splitext(os.path.basename(name))
    out_path = os.path.join(cfg.output_dir, f"{stem}.txt")
    try:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(plate_text)
            if error_msg:
                f.write(f"\nERROR: {error_msg}\n")
        logging.info("saved plate text to %s", out_path)
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("failed to write plate file %s: %s", out_path, exc)

    try:
        _move_blob(client, cfg, name, move_prefix)
    except Exception as exc:  # pylint: disable=broad-except
        logging.exception("failed to move processed %s: %s", name, exc)


def main() -> int:
    cfg = Config()
    try:
        _ensure_credentials()
    except EnvironmentError as exc:
        logging.error(str(exc))
        return 1

    client = storage.Client()
    bucket = client.bucket(cfg.bucket_name)
    if not bucket.exists():
        logging.error("bucket not found: %s", cfg.bucket_name)
        return 1

    recognizer = PlateRecognizer()
    logging.info("using detection_conf=%.3f", recognizer.confidence)
    fb_ref = _init_firebase(cfg)
    if fb_ref:
        logging.info("firebase db path: %s/plate-detected-now", cfg.firebase_db_url)
    else:
        logging.info("firebase push disabled")
    seen: Set[str] = set()
    logging.info(
        "watching bucket=%s prefix=%s interval=%.1fs output_dir=%s",
        cfg.bucket_name,
        cfg.prefix,
        cfg.poll_interval,
        cfg.output_dir,
    )

    try:
        while True:
            blobs = list(client.list_blobs(bucket, prefix=cfg.prefix))
            current = {blob.name for blob in blobs}
            new_items = sorted(current - seen)
            if new_items:
                for name in new_items:
                    process_blob(recognizer, client, cfg, name, fb_ref)
            seen = current
            time.sleep(cfg.poll_interval)
    except KeyboardInterrupt:
        logging.info("stopped by user")
    return 0


if __name__ == "__main__":
    sys.exit(main())
