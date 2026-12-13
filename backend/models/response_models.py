"""
Pydantic Response Models

Used by FastAPI for all API responses.
"""

from datetime import datetime
from typing import Any
from typing import Optional

from pydantic import BaseModel
from pydantic import ConfigDict


# ==========================================================
# Upload
# ==========================================================

class UploadResponse(BaseModel):

    status: str

    message: str

    file_path: str


# ==========================================================
# Face Analysis
# ==========================================================

class FaceAnalysisResponse(BaseModel):

    faces_detected: int | None

    faces: list[dict[str, Any]]

    model_config = ConfigDict(extra="allow")


# ==========================================================
# AI Detector
# ==========================================================

class AIDetectorResponse(BaseModel):

    scores: dict[str, float]

    architecture: str

    prediction: str

    prediction_index: int

    confidence: float

    confidence_percent: float

    confidence_label: str

    model: str

    device: str

    model_config = ConfigDict(extra="allow")


# ==========================================================
# Decision
# ==========================================================

class DecisionResponse(BaseModel):

    confidence: float | None

    score_type: str

    manual_review: bool

    review_below: float

    prediction: str

    authenticity_score: float | None

    components: dict[str, float]

    model_config = ConfigDict(extra="allow")


# ==========================================================
# Explanation
# ==========================================================

class ExplanationResponse(BaseModel):

    confidence_percent: float | None

    prediction: str

    confidence: float | None

    summary: str

    analysis: list[str]

    model_config = ConfigDict(extra="allow")


# ==========================================================
# Professional Report
# ==========================================================

class ProfessionalReportResponse(BaseModel):

    confidence_percent: float | None

    prediction: str

    confidence: float | None

    authenticity_score: float | None

    explanation: dict[str, Any]

    forensics: dict[str, Any]

    recommendation: list[str]

    risk: dict[str, Any]

    visuals: dict[str, Any]

    model_config = ConfigDict(extra="allow")


# ==========================================================
# Image Report
# ==========================================================

class ImageReportResponse(BaseModel):

    metadata: dict[str, Any]

    spatial: dict[str, float | None]

    forensic_crop: tuple[int, int, int, int]

    image: str

    ai_detector: AIDetectorResponse

    face_analysis: FaceAnalysisResponse

    ela: dict[str, Any]

    noise: dict[str, Any]

    jpeg: dict[str, Any]

    decision: DecisionResponse

    explanation: ExplanationResponse

    formatted_report: dict[str, Any]

    professional_report: ProfessionalReportResponse

    visuals: dict[str, Any]

    model_config = ConfigDict(extra="allow")


# ==========================================================
# Prediction
# ==========================================================

class PredictionResponse(BaseModel):

    status: str

    prediction: str

    confidence: float

    file_path: Optional[str] = None

    upload_id: int

    detection_id: int


# ==========================================================
# Complete Image Prediction
# ==========================================================

class ImagePredictionResponse(BaseModel):

    status: str

    prediction: str

    confidence: float | None

    file_path: Optional[str] = None

    upload_id: int

    detection_id: int

    report: ImageReportResponse


# ==========================================================
# History
# ==========================================================

class HistoryResponse(BaseModel):

    image_label: str | None = None

    report_available: bool = False

    detection_id: int

    upload_id: int

    filename: str

    file_type: str

    media_type: str

    prediction: str

    confidence: float | None

    model_name: str

    created_at: datetime


class TextPredictionResponse(PredictionResponse):
    media_type: str
    model_name: str
    report: dict[str, Any]
