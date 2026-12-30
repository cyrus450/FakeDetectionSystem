export interface DashboardStat {

  title: string;

  value: number | string;

  change: string;

  icon: string;

}

export interface DashboardDetection {
  detection_id?: number;
  report_available?: boolean;
  image_label?: string | null;
  filename: string;
  file_type: string;
  media_type: string;
  prediction: string;
  confidence: number | null;
  model_name: string;
  created_at: string;
}

export interface DashboardData {
  total_uploads: number;
  total_predictions: number;
  real_images: number;
  fake_images: number;
  image_count: number;
  video_count: number;
  audio_count: number;
  text_count: number;
  average_confidence: number;
  latest_detection: DashboardDetection | null;
  recent_detections: DashboardDetection[];
  system_status: {
    backend: string;
    database: string;
    models_loaded: number;
    total_models: number;
    detection_engine: string;
    last_updated: string;
  };
}
