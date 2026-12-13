"""Authenticated document analysis, saved results and private downloads."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models.response_models import TextPredictionResponse
from backend.models.user import User
from backend.security.auth_dependencies import get_current_user
from backend.services.text_detection_service import detect_text, redacted, saved_text

router = APIRouter(prefix="/detect", tags=["Text Detection"])
PRIVATE = {"Cache-Control": "private, no-store"}


@router.post("/text", response_model=TextPredictionResponse)
async def detect_text_api(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str | None, Form()] = None,
):
    response.headers.update(PRIVATE)
    return await detect_text(db, file, current_user, text)


@router.get("/text/{detection_id}", response_model=TextPredictionResponse)
def read_report(
    detection_id: int,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    response.headers.update(PRIVATE)
    return saved_text(db, current_user.id, detection_id)


@router.get("/text/{detection_id}/report.{extension}", response_class=Response)
def download(
    detection_id: int,
    extension: str,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    redact: bool = False,
):
    from fastapi import HTTPException

    from backend.services.text_pdf import render_pdf

    if extension not in ("pdf", "json"):
        raise HTTPException(404, "Unsupported export.")
    payload = saved_text(db, current_user.id, detection_id)
    if redact:
        payload = redacted(payload)
    data = (
        render_pdf(payload)
        if extension == "pdf"
        else json.dumps(payload, ensure_ascii=False, indent=2).encode()
    )
    name = f"text-analysis-{detection_id}{'-redacted' if redact else ''}.{extension}"
    return Response(
        data,
        media_type=f"application/{extension}",
        headers={**PRIVATE, "Content-Disposition": f'attachment; filename="{name}"'},
    )
