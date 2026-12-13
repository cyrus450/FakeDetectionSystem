"""One immutable report per new detection. Legacy rows remain summary-only."""

from sqlalchemy import ForeignKey, JSON, inspect, literal, select
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base
from backend.models.detection_result import DetectionResult


class ImageReport(Base):
    __tablename__ = "image_reports"

    detection_id: Mapped[int] = mapped_column(ForeignKey("detection_results.id", ondelete="CASCADE"),
                                              primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)


def reports_enabled(db):
    return inspect(db.connection()).has_table(ImageReport.__tablename__)


def report_available(db):
    # Do not load large JSON payloads into the dashboard or history list.
    exists = select(ImageReport.detection_id).where(ImageReport.detection_id == DetectionResult.id).exists()
    return (exists if reports_enabled(db) else literal(False)).label("report_available")


def image_verdict(db):
    """Return just the display label without transferring previews and landmark arrays."""
    if not reports_enabled(db):
        return literal(None).label("image_label")
    return (
        select(ImageReport.payload["report"]["decision"]["label"].as_string())
        .where(ImageReport.detection_id == DetectionResult.id)
        .correlate(DetectionResult)
        .scalar_subquery()
        .label("image_label")
    )
