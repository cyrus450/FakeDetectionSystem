"""Analyze locally and commit the upload, prediction and snapshot together."""

import asyncio
import hashlib
import json
import logging
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import inspect, select
from starlette.concurrency import run_in_threadpool

from backend.ai.text.inference import UnsupportedText, text_inference
from backend.config import TEXT_DIR
from backend.models.detection_result import DetectionResult
from backend.models.response_models import TextPredictionResponse
from backend.models.text_report import TextReport
from backend.models.upload import Upload
from backend.services.detection_result_service import save_detection_result
from backend.services.file_service import generate_filename
from backend.services.text_documents import MAX_SIZE, extract
from backend.services.upload_service import create_upload_record

logger = logging.getLogger(__name__)
slot = asyncio.Semaphore(1)


async def detect_text(db, file, current_user, text=None):
    if (file is None) == (text is None):
        raise HTTPException(400, "Paste text or upload one document.")
    if file is not None:
        name = Path((file.filename or "").replace("\\", "/")).name
        content = await file.read(MAX_SIZE + 1)
    else:
        name = "Pasted text.txt"
        content = text.encode("utf-8")
    async with slot:
        source, note = await run_in_threadpool(extract, name, content)
        path = TEXT_DIR / generate_filename(name)
        created = False
        try:
            report = await run_in_threadpool(text_inference.analyze, source)
            report["metadata"].update(
                filename=name,
                format="Paste" if file is None else path.suffix[1:].upper(),
                size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
                extraction=note,
            )
            with path.open("xb") as out:
                created = True
                path.chmod(0o600)
                out.write(content)
            TextReport.__table__.create(db.connection(), checkfirst=True)
            upload = create_upload_record(
                db, current_user.id, name, "text", str(path), commit=False
            )
            label = (
                "Text analysis v" + report["version"] + " / " + report["method"]["name"]
            )
            detection = save_detection_result(
                db,
                report["prediction"],
                report["confidence"],
                label,
                "text",
                upload_id=upload.id,
                commit=False,
            )
            report["metadata"]["created_at"] = detection.created_at.isoformat() + "Z"
            response = TextPredictionResponse(
                status="success",
                prediction=detection.prediction,
                confidence=detection.confidence,
                upload_id=upload.id,
                detection_id=detection.id,
                media_type="text",
                model_name=label,
                report=report,
            )
            payload = response.model_dump(mode="json")
            json.dumps(payload, allow_nan=False)
            db.add(TextReport(detection_id=detection.id, payload=payload))
            db.commit()
            return response
        except BaseException as exc:
            db.rollback()
            if created:
                path.unlink(missing_ok=True)
            if not isinstance(exc, Exception):
                raise
            if isinstance(exc, UnsupportedText):
                raise HTTPException(422, str(exc)) from exc
            logger.error("Text analysis failed (%s)", type(exc).__name__)
            raise HTTPException(
                503,
                "Text analysis is unavailable. Verify the local model and evaluation files.",
            ) from exc


def saved_text(db, user_id, detection_id):
    if inspect(db.connection()).has_table(TextReport.__tablename__):
        result = db.scalar(
            select(TextReport.payload)
            .join(DetectionResult, DetectionResult.id == TextReport.detection_id)
            .join(Upload, Upload.id == DetectionResult.upload_id)
            .where(
                Upload.user_id == user_id,
                DetectionResult.media_type == "text",
                TextReport.detection_id == detection_id,
            )
        )
        if result is not None:
            return result
    raise HTTPException(404, "This text report is unavailable.")


def redacted(payload):
    """Build a report with no user-provided filename, text, source hash or quotes."""
    report = payload["report"]
    metadata = {
        k: v for k, v in report["metadata"].items() if k not in {"filename", "sha256"}
    }
    metadata.update(filename="Redacted document", sha256="Omitted", redacted=True)
    passages = [{**p, "text": ""} for p in report["passages"]]
    return {**payload, "report": {**report, "metadata": metadata, "passages": passages}}
