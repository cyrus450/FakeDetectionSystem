"""
Image Detection API

Authenticated endpoint for complete
AI forensic image analysis.
"""

from io import BytesIO

from fastapi import (
    APIRouter,
    Depends,
    File,
    Response,
    UploadFile,
)
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.database.session import (
    get_db,
)
from backend.models.response_models import (
    ImagePredictionResponse,
)
from backend.models.user import User
from backend.security.auth_dependencies import (
    get_current_user,
)
from backend.services import image_review as review
from backend.services.image_detection_service import (
    detect_image,
    get_report,
)

router = APIRouter(
    prefix="/detect",
    tags=["Image Detection"],
)


@router.post(
    "/image",
    response_model=ImagePredictionResponse,
    summary="Complete Image Forensic Analysis",
)
async def image_detection(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload an image and run the complete
    AI forensic pipeline.
    """

    return await detect_image(
        db=db,
        file=file,
        current_user=current_user,
    )


@router.get("/image/{detection_id}", response_model=ImagePredictionResponse)
def read_report(
    detection_id: int,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    return get_report(db, current_user.id, detection_id)


@router.get(
    "/image/{detection_id}/report.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
def download_report(
    detection_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    from backend.services.image_pdf import render_pdf

    payload = review.export(db, current_user.id, detection_id)
    return Response(
        render_pdf(payload),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="image-analysis-{detection_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/image/{detection_id}/report.json")
def download_json(
    detection_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    return JSONResponse(
        review.export(db, current_user.id, detection_id),
        headers={
            "Content-Disposition": f'attachment; filename="image-analysis-{detection_id}.json"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/image/{detection_id}/feedback")
def read_feedback(
    detection_id: int,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    review.owned(db, current_user.id, detection_id)
    response.headers["Cache-Control"] = "private, no-store"
    return review.serialize(review.current(db, current_user.id, detection_id))


@router.put("/image/{detection_id}/feedback")
def set_feedback(
    detection_id: int,
    body: review.Correction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return review.record(db, current_user.id, detection_id, body)


@router.delete("/image/{detection_id}/feedback")
def remove_feedback(
    detection_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    review.record(db, current_user.id, detection_id, None)
    return Response(status_code=204)


@router.post(
    "/image/{detection_id}/reanalyze",
    response_model=ImagePredictionResponse,
    response_model_exclude={"file_path"},
)
async def reanalyze(
    detection_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    result, upload = review.owned(db, current_user.id, detection_id)
    content = review.original(upload)
    payload = review.prior(db, detection_id)
    review.digest(content, payload)
    return await detect_image(
        db,
        UploadFile(file=BytesIO(content), filename=upload.filename),
        current_user,
        previous=dict(
            detection_id=detection_id,
            prediction=result.prediction,
            model=result.model_name,
            score=None if result.model_name.startswith("C2PA /") else result.confidence,
            hash_checked=bool(payload),
        ),
    )
