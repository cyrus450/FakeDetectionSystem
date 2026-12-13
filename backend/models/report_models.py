"""
Professional Image Report Models

Pydantic models used by the Image Detection API.
"""

from typing import List
from typing import Dict
from typing import Optional

from pydantic import BaseModel


# ==========================================================
# AI Detector
# ==========================================================

class AIDetectorModel(BaseModel):

    model: str
    prediction: str
    prediction_index: int
    confidence: float
    confidence_percent: float
    confidence_label: str
    device: str


# ==========================================================
# Face Quality
# ==========================================================

class FaceQualityModel(BaseModel):

    blur: float
    brightness: float
    contrast: float
    sharpness: float


# ==========================================================
# Face Pose
# ==========================================================

class FacePoseModel(BaseModel):

    yaw: float
    pitch: float
    roll: float


# ==========================================================
# Face
# ==========================================================

class FaceModel(BaseModel):

    face_id: int

    bbox: List[float]

    confidence: float

    age: Optional[int] = None

    gender: Optional[str] = None

    quality: Optional[FaceQualityModel] = None

    pose: Optional[FacePoseModel] = None


# ==========================================================
# Face Analysis
# ==========================================================

class FaceAnalysisModel(BaseModel):

    faces_detected: int

    faces: List[FaceModel]


# ==========================================================
# ELA
# ==========================================================

class ELAModel(BaseModel):

    max_difference: int

    compression_quality: int


# ==========================================================
# Noise
# ==========================================================

class NoiseModel(BaseModel):

    mean_noise: float

    std_noise: float

    median_noise: float

    max_noise: float

    high_noise_ratio: float


# ==========================================================
# JPEG
# ==========================================================

class JPEGModel(BaseModel):

    jpeg_artifact_score: float

    vertical_block_score: float

    horizontal_block_score: float

    vertical_std: float

    horizontal_std: float


# ==========================================================
# Decision
# ==========================================================

class DecisionModel(BaseModel):

    prediction: str

    authenticity_score: float

    components: Dict[str, float]


# ==========================================================
# Explainability
# ==========================================================

class ExplanationModel(BaseModel):

    prediction: str

    confidence: float

    summary: str

    analysis: List[str]


# ==========================================================
# Visual Files
# ==========================================================

class VisualFilesModel(BaseModel):

    faces: str

    ela: str

    noise: str

    jpeg: str


# ==========================================================
# Risk
# ==========================================================

class RiskModel(BaseModel):

    level: str

    color: str

    message: str


# ==========================================================
# Professional Report
# ==========================================================

class ProfessionalReportModel(BaseModel):

    prediction: str

    confidence: float

    authenticity_score: float

    risk: RiskModel

    forensics: Dict[str, float]

    recommendation: List[str]

    explanation: ExplanationModel

    visuals: VisualFilesModel


# ==========================================================
# Complete Image Report
# ==========================================================

class ImageReportModel(BaseModel):

    image: str

    ai_detector: AIDetectorModel

    face_analysis: FaceAnalysisModel

    ela: ELAModel

    noise: NoiseModel

    jpeg: JPEGModel

    decision: DecisionModel

    explanation: ExplanationModel

    professional_report: ProfessionalReportModel

    visuals: Dict


# ==========================================================
# Final API Response
# ==========================================================

class ImageDetectionResponse(BaseModel):

    status: str

    prediction: str

    confidence: float

    file_path: str

    upload_id: int

    detection_id: int

    report: ImageReportModel