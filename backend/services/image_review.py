"""Private review queue. Only the local reviewer CLI can approve or promote."""

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import inspect, select, update

from backend.models.detection_result import DetectionResult
from backend.models.image_feedback import ImageCalibration as Calibration
from backend.models.image_feedback import ImageFeedback as Feedback
from backend.models.image_report import ImageReport, reports_enabled
from backend.models.upload import Upload
from backend.services.validation_service import MAX_IMAGE_SIZE


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    label: Literal[
        "generated", "edited", "photograph", "conventional", "ai_edited", "partial", "facial_edit", "unsure"
    ]
    source: str = Field(default="", max_length=100)
    note: str = Field(default="", max_length=500)
    consent: bool = False


def tables(db):
    for model in (Feedback, Calibration):
        model.__table__.create(db.connection(), checkfirst=True)


def enabled(db):
    return inspect(db.connection()).has_table(Feedback.__tablename__)


def owned(db, uid, did):
    row = db.execute(
        select(DetectionResult, Upload)
        .join(Upload, Upload.id == DetectionResult.upload_id)
        .where(Upload.user_id == uid, DetectionResult.id == did, DetectionResult.media_type == "image")
    ).first()
    if not row:
        raise HTTPException(404, "Image unavailable.")
    return row


def original(upload):
    from .image_detection_service import IMAGE_DIR

    path = Path(upload.file_path)
    try:
        if path.is_symlink() or path.resolve().parent != IMAGE_DIR.resolve() or not path.is_file():
            raise FileNotFoundError
        with path.open("rb") as f:
            content = f.read(MAX_IMAGE_SIZE + 1)
    except OSError as error:
        raise HTTPException(410, "Original unavailable. Upload a new copy to analyze it.") from error
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(413, "Original exceeds the size limit.")
    return content


def prior(db, did):
    return (
        db.scalar(select(ImageReport.payload).where(ImageReport.detection_id == did))
        if reports_enabled(db)
        else None
    )


def digest(content, payload):
    key = hashlib.sha256(content).hexdigest()
    if payload and payload["report"]["metadata"]["sha256"] != key:
        raise HTTPException(409, "Stored file differs from the original upload.")
    return key


def serialize(f):
    return (
        {k: getattr(f, k) for k in ("label", "source", "note", "consent", "state", "updated", "revision")}
        if f
        else None
    )


def current(db, uid, did):
    return (
        db.scalar(select(Feedback).where(Feedback.detection_id == did, Feedback.user_id == uid))
        if enabled(db)
        else None
    )


def disable(db, uid):
    db.execute(update(Calibration).where(Calibration.user_id == uid).values(active=False))


def record(db, uid, did, body):
    _, upload = owned(db, uid, did)
    tables(db)
    old = current(db, uid, did)
    if old and old.state == "approved":
        disable(db, uid)
    if body is None:
        if old:
            db.delete(old)
        db.commit()
        return None
    payload = prior(db, did)
    report = payload["report"] if payload else {}
    vision = report.get("visual_analysis", {})
    key = report["metadata"]["sha256"] if payload else digest(original(upload), None)
    f = old or Feedback(detection_id=did, user_id=uid)
    f.sha256 = key
    f.revision = uuid4().hex
    f.updated = datetime.now(timezone.utc).isoformat()
    f.state = "pending"
    f.label = body.label
    f.consent = body.consent and body.label != "unsure"
    f.source = body.source
    f.note = body.note
    # Subtle retouching cannot be supervised as whole-image synthesis.
    eligible = body.label in ("generated", "facial_edit", "photograph", "conventional") and not report.get(
        "origin", {}
    ).get("kind")
    f.score = vision.get("baseline") if f.consent and eligible else None
    f.policy_id = vision.get("policy_id")
    db.add(f)
    db.commit()
    return serialize(f)


def approved(db, uid):
    return list(
        db.scalars(
            select(Feedback)
            .where(Feedback.user_id == uid, Feedback.consent.is_(True), Feedback.state == "approved")
            .order_by(Feedback.detection_id)
        )
    )


def fingerprint(rows):
    return hashlib.sha256(",".join(f.revision for f in rows).encode()).hexdigest()


def learning(db, uid, key):
    if not enabled(db):
        return None, None
    entries = approved(db, uid)
    labels = {f.label for f in entries if f.sha256 == key}
    memory = next((f for f in entries if f.sha256 == key), None) if len(labels) == 1 else None
    model = db.scalar(
        select(Calibration)
        .where(Calibration.user_id == uid, Calibration.active.is_(True))
        .order_by(Calibration.id.desc())
    )
    if model and model.snapshot == fingerprint(entries):
        from backend.ai.image.origin.policy import policy

        if model.data["policy_id"] == policy()["id"]:
            return {"id": model.id, **model.data}, memory
    return None, memory


def export(db, uid, did):
    from .image_detection_service import get_report

    payload = get_report(db, uid, did)
    payload["feedback"] = serialize(current(db, uid, did))
    return payload
