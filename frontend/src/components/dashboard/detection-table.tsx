import Link from "next/link";
import { ArrowUpRight, FileAudio, FileImage, FileText, FileVideo, ScanLine } from "lucide-react";
import type { DashboardDetection } from "@/types/dashboard";
import s from "./dashboard.module.css";

const mediaIcons = { image: FileImage, video: FileVideo, audio: FileAudio, text: FileText };
const headings = ["File / media", "Prediction", "Score or evidence", "Model", "Date", "Report"];

function mediaOf(item: DashboardDetection) {
  const type = (item.media_type || item.file_type).toLowerCase();
  return (
    (Object.keys(mediaIcons) as (keyof typeof mediaIcons)[]).find((key) => type.startsWith(key)) ||
    "text"
  );
}

function verdict(item: DashboardDetection) {
  const text = item.media_type === "text";
  switch (item.prediction.toLowerCase()) {
    case "inconclusive":
      return { style: s.unclear, label: "Inconclusive" };
    case "fake":
      return {
        style: s.flag,
        label: item.confidence == null ? "Signed AI" : text ? "Likely AI" : "Fake",
      };
    case "real":
      return {
        style: s.real,
        label: text
          ? "Likely human"
          : item.media_type === "image"
            ? "Likely photographic"
            : "Authentic",
      };
    default:
      return { style: s.unclear, label: item.prediction };
  }
}

export function LocalDate({ value }: { value: string }) {
  const stamp = /(Z|[+-]\d\d:\d\d)$/.test(value) ? value : value + "Z";
  const date = new Date(stamp);
  const full = date.toLocaleString();
  return (
    <time dateTime={stamp} title={full} aria-label={full}>
      {date.toLocaleDateString(undefined, {
        day: "numeric",
        month: "short",
        year: date.getFullYear() === new Date().getFullYear() ? undefined : "numeric",
      })}
      <small>
        {date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", hour12: false })}
      </small>
    </time>
  );
}

export default function DetectionTable({
  detections,
  history = false,
}: {
  detections: DashboardDetection[];
  history?: boolean;
}) {
  if (!detections.length)
    return (
      <div className={s.empty}>
        <ScanLine size={32} />
        <strong>No detections yet</strong>
        <p>Choose a content type above to begin your first analysis.</p>
      </div>
    );
  return (
    <table aria-label={history ? "Detection history" : "Recent detections"} className={s.table}>
      <thead>
        <tr className={s.row + " " + s.head}>
          {headings.map((title) => (
            <th key={title} scope="col">
              {title}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {detections.map((item, index) => {
          const media = mediaOf(item);
          const Icon = mediaIcons[media];
          const { style, label } = verdict(item);
          const [model, ...details] = item.model_name.split(/ • | \/ (?=learned$)/);
          const detail = details.join(" • ");
          const hasReport = item.report_available && item.detection_id;
          return (
            <tr key={item.detection_id ?? index} className={s.row}>
              <td className={s.file} data-media={media}>
                <i>
                  <Icon size={18} />
                </i>
                <div>
                  <strong title={item.filename}>{item.filename}</strong>
                  <small>{media}</small>
                </div>
              </td>
              <td className={s.pred}>
                <span className={s.badge + " " + style}>
                  {item.image_label ||
                    (history && item.media_type !== "text" && item.confidence != null
                      ? item.prediction
                      : label)}
                </span>
              </td>
              <td className={s.evidence + " " + (item.confidence == null ? s.verified : s.number)}>
                {item.confidence == null
                  ? "Verified declaration"
                  : (item.confidence * 100).toFixed(2) + "%"}
                {history && item.confidence != null && (
                  <div className={s.meter} aria-hidden>
                    <span style={{ width: item.confidence * 100 + "%" }} />
                  </div>
                )}
              </td>
              <td className={s.model} title={item.model_name}>
                {model}
                {detail && <small>{detail}</small>}
              </td>
              <td className={s.date}>
                <LocalDate value={item.created_at} />
              </td>
              <td className={s.reportCell}>
                {hasReport ? (
                  <Link
                    href={`/history/${item.media_type === "text" ? "text" : "image"}/${item.detection_id}`}
                    className={s.report}
                    aria-label={"View report for " + item.filename}
                  >
                    View report <ArrowUpRight size={15} />
                  </Link>
                ) : (
                  (item.media_type === "image" || item.media_type === "text") && (
                    <small>Summary only</small>
                  )
                )}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
