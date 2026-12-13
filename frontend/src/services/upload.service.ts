import type { TextAnalysisReport } from "@/types/text-analysis";
import api from "@/lib/api";
import { API_ENDPOINTS } from "@/lib/constants";

type Reading = { title: string; value: string; detail: string };
type Scores = { real: number; fake: number };

type CameraTest = {
  n: number;
  counts: {
    photo_accepted?: number;
    photo_review?: number;
    photo_flagged?: number;
  };
};
export interface ImageAnalysisReport {
  assessment?: {
    origin: string;
    camera: string | null;
    edits: string;
    face: string;
    edit_tool: string | null;
    tool: string | null;
    scope: string;
    source_status: string;
    signals: Record<string, string>;
    limitations: string;
  };
  previous?: {
    detection_id: number;
    prediction: string;
    score: number | null;
    model: string;
    hash_checked: boolean;
  };
  reviewed_copy?: { detection_id: number; label: string; source: string };
  calibration?: {
    id: number;
    train: number;
    holdout: number;
    before: { brier: number };
    after: { brier: number };
  };
  origin?: {
    status: string;
    kind?: string;
    issuer?: string;
    signer?: string;
    agent?: string;
    note: string;
    watermarks: string[];
    watermark_note: string;
    tags: Record<string, string>;
    checks?: string[];
    notices?: string[];
    anchor_sha256: string;
    timeline: {
      action: string;
      description: string;
      type: string;
      signer: string;
      issuer: string;
      agent: string;
      time: string;
      algorithm: string;
    }[];
  };
  visual_analysis?: {
    intercept: number;
    portrait_score?: number | null;
    uncalibrated?: number;
    baseline?: number;
    calibration_method?: string;
    calibration_curve?: { x: number[]; y: number[] } | null;
    previous_review?: boolean;
    previous_score?: number | null;
    corroboration_limit?: number;
    scan?: { type: string; box: number[]; score: number }[];
    sampling?: Reading[];
    terms?: {
      name: string;
      value: number;
      weight: number;
      log_odds: number;
      contribution: number;
    }[];
    generation_score: number;

    size: [number, number];
    regions: { type: string; box: number[]; score: number }[];
    source: {
      estimate?: string;
      similarity: number;
      margin: number;
      families: number;
      centers: number;
    };
  };

  specialists: {
    encoder: string | null;
    scores: { generation?: number; portrait?: number };
  };
  ai_detector: {
    model: string;
    architecture: string;
    device: string;
    prediction: string;
    scores: Scores;
  };
  decision: {
    basis?: string;
    label?: string;
    visual_prediction?: string;
    visual_warnings?: string[];
    model: string;
    manual_review: boolean;
    review_below: number;
    route: string;
    task: string;
    components: Scores;
    version: string;
    review_reasons: string[];
  };
  forensic_crop: [number, number, number, number];
  explanation: { summary: string; analysis: string[] };
  metadata: {
    filename: string;
    created_at: string;
    orientation: number;
    size_bytes: number;
    sha256: string;
    format: string;
    width: number;
    height: number;
    exif_present: boolean;
    color_mode: string;
    analysis_ms: number;
  };
  professional_report: { recommendation: string[] };
  visuals: { files: Record<string, string> };
  face_analysis: {
    faces_detected: number | null;
    coordinate_size?: [number, number];
    faces: Array<{
      confidence: number;
      bbox: number[];
      readings: Omit<Reading, "detail">[];
      landmarks: { num_landmarks: number; landmarks: [number, number][] };
    }>;
  };
  evidence: {
    source_note?: string;
    phone_tests?: Record<string, { v2: CameraTest; v3: CameraTest }>;
    device_tests?: Record<string, CameraTest>;
    selected?: string;
    residual_comparison?: { model: string; macro_brier: number }[];
    validation?: {
      name: string;
      brier: number;
      ece: number;
      macro_brier: number;
      automatic_eligible: boolean;
    }[];
    calculation?: string;
    maps: { key: string; title: string; detail: string }[];
    measurements: { name: string; readings: Reading[] }[];
    models: { title: string; detail: string; score: number }[];
    method: string;
    face_note: string;
    benchmark_note: string;
    caution?: string;
    stress_note: string;
    metrics_note: string;
    benchmarks: {
      variant: string;
      name: string;
      n: number;
      reference: number;
      ece?: number;
      brier?: number;
      routed: number;
      reviews: number;
      coverage?: number;
      correct: number;
      false_flags: number;
      misses: number;
      metrics: {
        precision: number;
        recall: number;
        specificity: number;
        f1: number;
        roc_auc: number;
      };
    }[];
  };
}

export interface DetectionResponse {
  status: string;
  prediction: string;
  confidence: number | null;
  file_path: string | null;
  upload_id: number;
  detection_id: number;
  model_name?: string;
  media_type?: string;
  report?: ImageAnalysisReport | TextAnalysisReport;
}

export type UploadModality = "image" | "video" | "audio" | "text";

class UploadService {
  private getEndpoint(file: File, expectedModality?: UploadModality): string {
    const type = file.type.toLowerCase();
    const name = file.name.toLowerCase();

    const modality: UploadModality | null = type.startsWith("image/")
      ? "image"
      : type.startsWith("video/")
        ? "video"
        : type.startsWith("audio/")
          ? "audio"
          : /\.(txt|docx|pdf)$/.test(name)
            ? "text"
            : null;

    if (!modality) throw new Error("Unsupported file type.");
    if (expectedModality && modality !== expectedModality) {
      throw new Error(
        `Please select a ${expectedModality} file for this page.`,
      );
    }

    if (modality === "image") {
      if (!/\.(jpe?g|png|webp)$/.test(name))
        throw new Error("Choose a JPEG, PNG or WebP image.");
      if (file.size > 10 * 1024 * 1024)
        throw new Error("Image exceeds the 10 MiB limit.");

      return API_ENDPOINTS.DETECTION.IMAGE;
    }

    if (modality === "video") {
      return API_ENDPOINTS.DETECTION.VIDEO;
    }

    if (modality === "audio") {
      return API_ENDPOINTS.DETECTION.AUDIO;
    }

    if (modality === "text") {
      if (file.size > 5 * 1024 * 1024)
        throw new Error("Text files must be at most 5 MiB.");
      return API_ENDPOINTS.DETECTION.TEXT;
    }

    throw new Error("Unsupported file type.");
  }

  async upload(
    file: File,
    expectedModality?: UploadModality,
    onProgress?: (progress: number) => void,
  ): Promise<DetectionResponse> {
    if (!file) {
      throw new Error("No file selected.");
    }

    const endpoint = this.getEndpoint(file, expectedModality);

    const formData = new FormData();

    formData.append("file", file);

    const response = await api.post<DetectionResponse>(endpoint, formData, {
      timeout: endpoint === API_ENDPOINTS.DETECTION.TEXT ? 240000 : 60000,
      headers: {
        "Content-Type": "multipart/form-data",
      },

      onUploadProgress: (progressEvent) => {
        if (!progressEvent.total) {
          return;
        }

        const progress = Math.round(
          (progressEvent.loaded / progressEvent.total) * 100,
        );

        onProgress?.(progress);
      },
    });

    return response.data;
  }
}

const uploadService = new UploadService();

export default uploadService;
