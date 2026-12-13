export interface HistoryItem {

  detection_id: number;
  report_available?: boolean;
  image_label?: string | null;

  upload_id: number;

  filename: string;

  file_type: string;

  media_type: string;

  prediction: string;

  confidence: number | null;

  model_name: string;

  created_at: string;

}