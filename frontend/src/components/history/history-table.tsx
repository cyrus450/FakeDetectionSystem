import type { HistoryItem } from "@/types/history";
import DetectionTable from "../dashboard/detection-table";
import dashboard from "../dashboard/dashboard.module.css";

export default function HistoryTable({
  history,
  filtered,
}: {
  history: HistoryItem[];
  filtered: boolean;
}) {
  return history.length ? (
    <div className={dashboard.dashboard}>
      <DetectionTable detections={history} history />
    </div>
  ) : (
    <div className="emptyMessage" role="status">
      {filtered
        ? "No reports match these filters. Try another search."
        : "Upload an image, video, audio or text file to begin."}
    </div>
  );
}
