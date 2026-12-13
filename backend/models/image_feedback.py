"""Mutable review records are independent of immutable analysis snapshots."""

from sqlalchemy import JSON, Boolean, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.base import Base


class ImageFeedback(Base):
    __tablename__ = "image_feedback"
    detection_id: Mapped[int] = mapped_column(
        ForeignKey("detection_results.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    revision: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(100))
    note: Mapped[str] = mapped_column(String(500))
    consent: Mapped[bool] = mapped_column(Boolean)
    state: Mapped[str] = mapped_column(String(16))
    policy_id: Mapped[str | None] = mapped_column(String(20))
    score: Mapped[float | None] = mapped_column(Float)
    updated: Mapped[str] = mapped_column(String(40))


class ImageCalibration(Base):
    __tablename__ = "image_calibrations"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    snapshot: Mapped[str] = mapped_column(String(64))
    data: Mapped[dict] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
