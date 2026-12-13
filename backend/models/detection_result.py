from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime
from sqlalchemy import Float
from sqlalchemy import ForeignKey
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Text

from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from backend.database.base import Base


class DetectionResult(Base):

    __tablename__ = "detection_results"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    upload_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("uploads.id"),
        nullable=True
    )

    media_type: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default="image"
    )

    input_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True
    )

    prediction: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    model_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )