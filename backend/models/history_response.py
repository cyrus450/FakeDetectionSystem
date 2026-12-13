from datetime import datetime

from pydantic import BaseModel


class HistoryItem(BaseModel):

    detection_id: int
    upload_id: int

    filename: str
    media_type: str

    prediction: str
    confidence: float

    model_name: str

    created_at: datetime

    class Config:
        from_attributes = True


class HistoryResponse(BaseModel):

    status: str

    total: int

    history: list[HistoryItem]