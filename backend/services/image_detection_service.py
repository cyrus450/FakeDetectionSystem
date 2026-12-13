"""Validate, analyze and atomically persist authenticated image uploads."""

import asyncio
import hashlib
import logging
from io import BytesIO
from pathlib import Path
from time import perf_counter

from fastapi import HTTPException, UploadFile
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.ai.image.explainability.evidence import describe
from backend.ai.image.pipeline import image_pipeline
from backend.ai.image.preprocessing import primary_image_format
from backend.config import IMAGE_DIR
from backend.models.detection_result import DetectionResult
from backend.models.image_report import ImageReport, reports_enabled
from backend.models.response_models import ImagePredictionResponse
from backend.models.upload import Upload
from backend.services.detection_result_service import save_detection_result
from backend.services.file_service import generate_filename
from backend.services.upload_service import create_upload_record
from backend.services.validation_service import MAX_IMAGE_SIZE

from . import image_review

logger = logging.getLogger(__name__)
FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
MAX_PIXELS = 25_000_000
# Each image can consume substantial decoded memory on a shared laptop.
analysis_slot = asyncio.Semaphore(1)


def validate_image(content, suffix):
    try:
        with Image.open(BytesIO(content)) as image:
            if primary_image_format(image) != FORMATS[suffix]:
                raise HTTPException(400, "Image content does not match the filename extension.")
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Image exceeds the 25 megapixel limit.")
            # The initial MPO frame is the primary JPEG. Do not decode embedded
            # pictures as separate uploads or accept animated PNG/WebP files.
            if image.format != "MPO" and getattr(image, "n_frames", 1) != 1:
                raise HTTPException(400, "Upload a single still image.")
            image.verify()
        with Image.open(BytesIO(content)) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise HTTPException(400, "Unreadable or corrupted image.") from error


async def detect_image(db: Session, file: UploadFile, current_user, previous=None):
    filename = Path((file.filename or "").replace("\\", "/")).name
    suffix = Path(filename).suffix.lower()
    if suffix not in FORMATS or "\x00" in filename:
        raise HTTPException(400, "Supported formats are JPEG, PNG and WebP.")
    if len(filename) > 255:
        raise HTTPException(400, "Choose an image with a shorter filename.")
    if file.size is not None and file.size > MAX_IMAGE_SIZE:
        raise HTTPException(413, "Image exceeds the 10 MiB limit.")
    async with analysis_slot:
        content = await file.read(MAX_IMAGE_SIZE + 1)
        if len(content) > MAX_IMAGE_SIZE:
            raise HTTPException(413, "Image exceeds the 10 MiB limit.")
        await run_in_threadpool(validate_image, content, suffix)
        path = IMAGE_DIR / generate_filename(filename)
        created = False
        try:
            with path.open("xb") as output:
                created = True
                path.chmod(0o600)
                output.write(content)
            start = perf_counter()
            key = hashlib.sha256(content).hexdigest()
            calibration, memory = image_review.learning(db, current_user.id, key)
            report = await run_in_threadpool(
                image_pipeline.analyze, path, calibration["model"] if calibration else None
            )
            if previous:
                report["previous"] = previous
            if calibration:
                report["calibration"] = calibration
            if memory:
                report["reviewed_copy"] = {
                    "label": memory.label,
                    "source": memory.source,
                    "detection_id": memory.detection_id,
                }
            report["image"] = filename
            report["metadata"].update(
                filename=filename,
                size_bytes=len(content),
                sha256=key,
                analysis_ms=round((perf_counter() - start) * 1000),
            )
            describe(report, verified=len(image_pipeline.specialists) == 2)
            # Add the table on first use for pre-existing installations.
            ImageReport.__table__.create(db.connection(), checkfirst=True)
            decision = report["decision"]
            upload = create_upload_record(db, current_user.id, filename, "image", str(path), commit=False)
            detection = save_detection_result(
                db,
                decision["prediction"],
                decision["visual_score"],
                decision["model"],
                "image",
                upload_id=upload.id,
                commit=False,
            )
            report["metadata"]["created_at"] = detection.created_at.isoformat() + "Z"
            response = ImagePredictionResponse(
                status="success",
                prediction=detection.prediction,
                confidence=decision["confidence"],
                file_path=str(path),
                upload_id=upload.id,
                detection_id=detection.id,
                report=report,
            )
            # Validate serialization before making either row visible to history.
            payload = response.model_dump(
                mode="json", exclude={"file_path": True, "report": {"professional_report": {"visuals"}}}
            )
            db.add(ImageReport(detection_id=detection.id, payload=payload))
            db.commit()
            return response
        except BaseException as error:
            db.rollback()
            if created:
                path.unlink(missing_ok=True)
            if not isinstance(error, Exception):
                raise
            logger.exception("Image detection failed")
            raise HTTPException(500, "Image analysis could not be completed.") from error


def get_report(db: Session, user_id: int, detection_id: int):
    payload = None
    if reports_enabled(db):
        payload = db.scalar(
            select(ImageReport.payload)
            .join(DetectionResult, DetectionResult.id == ImageReport.detection_id)
            .join(Upload, Upload.id == DetectionResult.upload_id)
            .where(
                Upload.user_id == user_id,
                DetectionResult.media_type == "image",
                ImageReport.detection_id == detection_id,
            )
        )
    if payload is None:
        raise HTTPException(404, "This image report is unavailable.")
    payload["report"]["professional_report"]["visuals"] = payload["report"]["visuals"]["files"]
    return payload
