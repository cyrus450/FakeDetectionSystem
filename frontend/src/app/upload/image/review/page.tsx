"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowLeft, History, RotateCw, Square } from "lucide-react";
import AppShell from "@/components/layout/app-shell";
import { FeedbackForm } from "@/components/upload/image-origin";
import s from "@/components/upload/image.module.css";
import ui from "@/components/upload/origin.module.css";
import { useHistory } from "@/hooks/use-history";
import api, { getApiErrorMessage } from "@/lib/api";
import type { DetectionResponse } from "@/services/upload.service";

function Review() {
  const { history, refreshHistory, error, loading } = useHistory();
  const [filter, search] = useState("");
  const [chosen, select] = useState<number[]>([]);
  const [expanded, expand] = useState<number>();
  const [results, update] = useState<
    Record<number, { id?: number; message: string }>
  >({});
  const [working, setWorking] = useState(false);
  const [status, announce] = useState("");
  const halt = useRef(false);
  const rows = history.filter(
    (x) =>
      x.media_type === "image" &&
      [x.filename, x.prediction, "#" + x.detection_id, x.model_name]
        .join(" ")
        .toLowerCase()
        .includes(filter.trim().toLowerCase()),
  );
  async function run() {
    if (working) return;
    halt.current = false;
    setWorking(true);
    let count = 0,
      failed = 0;
    try {
      for (const id of chosen) {
        if (halt.current) break;
        announce(`Analyzing #${id} · ${count + 1} of ${chosen.length}`);
        try {
          const { data } = await api.post<DetectionResponse>(
            `/detect/image/${id}/reanalyze`,
            null,
            { timeout: 120000 },
          );
          const message =
            data.report && !("kind" in data.report)
              ? data.report.decision.label || data.prediction
              : data.prediction;
          update((old) => ({
            ...old,
            [id]: { id: data.detection_id, message },
          }));
          select((old) => old.filter((x) => x !== id));
        } catch (err) {
          failed++;
          update((old) => ({
            ...old,
            [id]: { message: getApiErrorMessage(err) },
          }));
        }
        count++;
      }
      announce(
        `${count - failed} new reports · ${failed} failed · ${chosen.length - count} skipped`,
      );
      await refreshHistory();
    } finally {
      setWorking(false);
    }
  }
  return (
    <div className={s.workspace}>
      <header className={s.heading}>
        <div>
          <Link href="/upload/image" className={s.eyebrow}>
            <ArrowLeft size={16} />
            Image analysis
          </Link>
          <h1>Review past images</h1>
          <p>
            Compare a new analysis with an earlier result or send a correction.
            Each rerun saves a new upload and report. Your earlier records stay
            intact.
          </p>
        </div>
        <Link href="/history" className={s.secondary}>
          <History size={16} />
          All history
        </Link>
      </header>
      <section className={ui.strip}>
        <input
          aria-label="Filter images"
          type="search"
          className={ui.filter}
          value={filter}
          onChange={(e) => search(e.target.value)}
          placeholder="Filter by file, result, model or #ID"
        />
        <div className={s.actions}>
          <button
            className={s.secondary}
            onClick={() => select(rows.map((x) => x.detection_id))}
            disabled={working || !rows.length}
          >
            Select {rows.length} shown
          </button>
          <button
            className={s.secondary}
            onClick={() => select([])}
            disabled={working || !chosen.length}
          >
            Clear
          </button>
          {working ? (
            <button
              className={s.primary}
              onClick={() => {
                halt.current = true;
                announce("Stopping after the current image…");
              }}
            >
              <Square size={14} />
              Stop
            </button>
          ) : (
            <button
              className={s.primary}
              onClick={run}
              disabled={!chosen.length}
            >
              <RotateCw size={16} />
              Reanalyze ({chosen.length})
            </button>
          )}
        </div>
      </section>
      {status && <p role="status">{status}</p>}
      {error && (
        <p className={s.error} role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p>Loading your images…</p>
      ) : !rows.length ? (
        <p>No images match this view.</p>
      ) : (
        <div className={ui.rows}>
          {rows.map((row) => {
            const id = row.detection_id;
            const next = results[id];
            return (
              <section key={id}>
                <div className={ui.entry}>
                  <label className={ui.choice}>
                    <input
                      type="checkbox"
                      disabled={working}
                      checked={chosen.includes(id)}
                      onChange={(e) =>
                        select(
                          e.target.checked
                            ? [...chosen, id]
                            : chosen.filter((x) => x !== id),
                        )
                      }
                    />
                    <div>
                      <h3>
                        #{id} · {row.filename}
                      </h3>
                      <small>
                        {row.image_label ||
                          (row.model_name.startsWith("C2PA /")
                            ? "Signed AI"
                            : row.prediction)}{" "}
                        · {row.model_name} ·{" "}
                        {new Date(row.created_at).toLocaleDateString()}
                      </small>
                    </div>
                  </label>
                  <div className={s.actions}>
                    {row.report_available && (
                      <Link href={`/history/image/${id}`}>Open report</Link>
                    )}
                    <button
                      onClick={() => expand(expanded === id ? undefined : id)}
                      aria-expanded={expanded === id}
                    >
                      {expanded === id ? "Close" : "Feedback"}
                    </button>
                  </div>
                </div>
                {next &&
                  (next.id ? (
                    <p>
                      After reanalysis ·{" "}
                      <Link
                        className={s.link}
                        href={`/history/image/${next.id}`}
                      >
                        #{next.id} · {next.message} →
                      </Link>
                    </p>
                  ) : (
                    <p role="alert" className={s.error}>
                      {next.message}
                    </p>
                  ))}
                {expanded === id && <FeedbackForm id={id} />}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
export default function Page() {
  return (
    <AppShell>
      <Review />
    </AppShell>
  );
}
