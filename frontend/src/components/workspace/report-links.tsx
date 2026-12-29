import { ArrowRight, ArrowUpRight, FileImage, FileText, type LucideIcon } from "lucide-react";
import type { CSSProperties } from "react";
import Link from "next/link";
import { useHistory } from "@/hooks/use-history";
import { LocalDate } from "../dashboard/detection-table";

export function Features({
  items,
}: {
  items: readonly (readonly [LucideIcon, string, string, string])[];
}) {
  return items.map(([Icon, title, detail, color]) => (
    <div className="feature" key={title} style={{ "--rgb": color } as CSSProperties}>
      <i>
        <Icon size={19} />
      </i>
      <div>
        <h4>{title}</h4>
        <p>{detail}</p>
      </div>
    </div>
  ));
}

export function RecentReports({ media }: { media: "image" | "text" }) {
  const { history, loading, error, refreshHistory } = useHistory();
  const rows = history
    .filter((row) => row.media_type === media && row.report_available)
    .slice(0, 3);

  const Icon = media === "image" ? FileImage : FileText;
  return (
    <>
      <div className="sec">
        <h3>Recent {media} reports</h3>
        <Link className="link" href="/history">
          All history <ArrowRight size={16} />
        </Link>
      </div>
      <div className="records">
        {rows.map((row) => {
          const prediction = row.prediction.toLowerCase();
          const label =
            media === "text"
              ? prediction === "fake"
                ? "Likely AI"
                : prediction === "real"
                  ? "Likely human"
                  : "Inconclusive"
              : row.image_label || row.prediction;
          const tone =
            prediction === "real" ? "positive" : prediction === "fake" ? "flag" : "unclear";
          return (
            <Link
              prefetch={false}
              className="record"
              data-kind={media}
              key={row.detection_id}
              href={"/history/" + media + "/" + row.detection_id}
            >
              <i>
                <Icon size={17} />
              </i>
              <strong title={"#" + row.detection_id + " · " + row.filename}>{row.filename}</strong>
              <span>
                <span className={"badge " + tone}>{label}</span>
              </span>
              <LocalDate value={row.created_at} />
              <span className="report">
                View report <ArrowUpRight size={15} />
              </span>
            </Link>
          );
        })}
        {!rows.length &&
          (loading ? (
            <p className="emptyMessage" role="status">
              Loading reports…
            </p>
          ) : error ? (
            <div className="problem" role="alert">
              Couldn’t load your reports.
              <button className="retry" onClick={refreshHistory}>
                Retry
              </button>
            </div>
          ) : (
            <p className="emptyMessage">Your saved {media} reports will appear here.</p>
          ))}
      </div>
    </>
  );
}
