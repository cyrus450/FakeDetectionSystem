"""
History Service

Returns all previous detections
for the authenticated user.
"""

from sqlalchemy.orm import Session

from backend.models.upload import Upload
from backend.models.image_report import image_verdict, report_available
from backend.models.text_report import text_report_exists
from backend.models.detection_result import DetectionResult


def get_detection_history(
    db: Session,
    user_id: int,
):
    """
    Returns every detection belonging
    to the current user ordered by
    newest first.
    """

    results = (

        db.query(

            Upload.id.label("upload_id"),

            image_verdict(db),
            (report_available(db) | text_report_exists(db)).label("report_available"),
            Upload.filename,

            Upload.file_type,

            DetectionResult.id.label("detection_id"),

            DetectionResult.media_type,

            DetectionResult.prediction,

            DetectionResult.confidence,

            DetectionResult.model_name,

            DetectionResult.created_at,

        )

        .join(

            DetectionResult,

            Upload.id == DetectionResult.upload_id,

        )

        .filter(

            Upload.user_id == user_id,

        )

        .order_by(

            DetectionResult.created_at.desc(),

        )

        .all()

    )

    history = []

    for result in results:

        history.append(

            {

                "upload_id": result.upload_id,

                "detection_id": result.detection_id,

                "report_available": result.report_available,
                "image_label": result.image_label,
                "filename": result.filename,

                "file_type": result.file_type,

                "media_type": result.media_type,

                "prediction": result.prediction,

                "confidence": None if result.model_name.startswith("C2PA /") else result.confidence,

                "model_name": result.model_name,

                "created_at": result.created_at,

            }

        )

    return history