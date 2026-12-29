"use client";

import { Suspense, useMemo, useState } from "react";
import { Search, ArrowRight } from "lucide-react";
import { useSearchParams } from "next/navigation";

import Link from "next/link";
import AppShell from "@/components/layout/app-shell";
import HistoryTable from "@/components/history/history-table";

import { useHistory } from "@/hooks/use-history";

export default function HistoryPage() {
  return (
    <Suspense
      fallback={
        <AppShell>
          <p className="py-16 text-center text-zinc-400">Loading detection history…</p>
        </AppShell>
      }
    >
      <HistoryContent />
    </Suspense>
  );
}

function HistoryContent() {
  const params = useSearchParams();
  return <HistoryList key={params.get("q") ?? ""} initial={params.get("q") ?? ""} />;
}
function HistoryList({ initial }: { initial: string }) {
  const { history, loading, error, refreshHistory } = useHistory();

  const [query, setQuery] = useState(initial);
  const [mediaType, setMediaType] = useState("all");
  const [prediction, setPrediction] = useState("all");
  const scored = history.flatMap((row) => (row.confidence == null ? [] : [row.confidence]));
  const filtered = useMemo(
    () =>
      history.filter((item) => {
        const term = query.trim().toLowerCase();
        return (
          (!term ||
            [item.filename, item.model_name, item.media_type, item.prediction].some((value) =>
              value.toLowerCase().includes(term),
            )) &&
          (mediaType === "all" || item.media_type === mediaType) &&
          (prediction === "all" || item.prediction.toLowerCase() === prediction)
        );
      }),
    [history, mediaType, prediction, query],
  );

  return (
    <AppShell loading={loading} refresh={refreshHistory}>
      <div className="view">
        <div className="sec all">
          <h3>Detection history</h3>
          <Link className="link" href="/upload/image/review">
            Review past images <ArrowRight size={16} />
          </Link>
        </div>
        <div className="panel filters">
          <Search size={18} />
          <input
            type="search"
            aria-label="Filter reports"
            placeholder="Search files, models, or results"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select
            aria-label="Media type"
            value={mediaType}
            onChange={(event) => setMediaType(event.target.value)}
          >
            <option value="all">All media</option>
            <option value="image">Images</option>
            <option value="video">Videos</option>
            <option value="audio">Audio</option>
            <option value="text">Text</option>
          </select>
          <select
            aria-label="Prediction"
            value={prediction}
            onChange={(event) => setPrediction(event.target.value)}
          >
            <option value="all">All results</option>
            <option value="real">Authentic</option>
            <option value="fake">Fake</option>
            <option value="inconclusive">Inconclusive</option>
          </select>
        </div>
      </div>
      {loading ? (
        <p role="status" className="emptyMessage">
          Loading detection history…
        </p>
      ) : error ? (
        <div className="problem" role="alert">
          {error}{" "}
          <button className="retry" onClick={refreshHistory}>
            Retry
          </button>
        </div>
      ) : (
        <>
          <div className="historySummary">
            <Summary label="Total" value={history.length} />
            <Summary
              label="Authentic"
              value={history.filter((item) => item.prediction.toLowerCase() === "real").length}
            />
            <Summary
              label="Fake"
              value={history.filter((item) => item.prediction.toLowerCase() === "fake").length}
            />
            <Summary
              label="Average model score"
              value={`${scored.length ? ((scored.reduce((sum, value) => sum + value, 0) / scored.length) * 100).toFixed(1) : "0"}%`}
            />
          </div>
          <HistoryTable history={filtered} filtered={history.length > 0} />
        </>
      )}
    </AppShell>
  );
}
function Summary({ label, value }: { label: string; value: number | string }) {
  return (
    <div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
