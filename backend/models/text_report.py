"""Owner-accessible text analysis snapshots for new detections."""

from sqlalchemy import JSON, ForeignKey, inspect, literal, select
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base
from backend.models.detection_result import DetectionResult


class TextReport(Base):
    __tablename__ = "text_reports"
    detection_id: Mapped[int] = mapped_column(
        ForeignKey("detection_results.id", ondelete="CASCADE"), primary_key=True
    )
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)


def text_report_exists(db):
    if not inspect(db.connection()).has_table(TextReport.__tablename__):
        return literal(False)
    return (
        select(TextReport.detection_id)
        .where(TextReport.detection_id == DetectionResult.id)
        .exists()
    )
