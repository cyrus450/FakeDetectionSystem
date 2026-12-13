"use client";

import { useState } from "react";
import Link from "next/link";
import { useDropzone } from "react-dropzone";
import {
  ArrowUpRight,
  BookOpenText,
  FileUp,
  ChevronRight,
  History,
  FileText,
  TextCursorInput,
  LoaderCircle,
  LockKeyhole,
  X,
  ScanText,
  ChartNoAxesCombined,
  Highlighter,
  FileDown,
} from "lucide-react";
import api, { getApiErrorMessage } from "@/lib/api";
import { useHistory } from "@/hooks/use-history";
import type { DetectionResponse } from "@/services/upload.service";
import TextReport from "./text-report";
import s from "./image.module.css";
import t from "./text.module.css";

const features = [
  [
    Highlighter,
    "Read passage by passage",
    "Inspect changes in writing patterns and see how selected sentences affect the score.",
  ],
  [
    ChartNoAxesCombined,
    "Compare the models",
    "Explore writing style, model scores and performance on unseen excerpts.",
  ],
  [
    FileDown,
    "Keep a private report",
    "Save PDF or JSON with the full text or download a redacted version.",
  ],
] as const;

export default function TextWorkspace() {
  const [mode, setMode] = useState<"paste" | "file">("paste");
  const [draft, setDraft] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<DetectionResponse>();
  const { history, refreshHistory } = useHistory();
  const recent = history
    .filter((x) => x.media_type === "text" && x.report_available)
    .slice(0, 3);
  const words = draft.trim() ? draft.trim().split(/\s+/).length : 0;
  const characters = Array.from(draft).length;
  const paragraphs = draft.trim() ? draft.trim().split(/\n\s*\n/).length : 0;
  const sentences = draft.trim()
    ? draft.trim().split(/(?<=[.!?])\s+|\n+/).length
    : 0;
  const exceeded = words > 12000 || characters > 100000;
  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    accept: {
      "text/plain": [".txt"],
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        [".docx"],
    },
    multiple: false,
    disabled: busy,
    noClick: true,
    noKeyboard: true,
    maxSize: 5 * 1024 * 1024,
    minSize: 1,
    onDrop(files, invalid) {
      setFile(files[0] ?? null);
      setError(
        invalid.length
          ? "Choose one non-empty TXT, PDF or DOCX file up to 5 MiB."
          : "",
      );
    },
  });
  async function submit() {
    if (busy) return;
    setBusy(true);
    setError("");
    const data = new FormData();
    if (mode === "file" && file) data.append("file", file);
    else data.append("text", draft);
    try {
      const response = await api.post<DetectionResponse>("/detect/text", data, {
        timeout: 240000,
      });
      if (!response.data.report || !("kind" in response.data.report))
        throw Error("Missing report");
      setResult(response.data);
      void refreshHistory();
    } catch (e) {
      setError(getApiErrorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  function reset() {
    setFile(null);
    setDraft("");
    setError("");
    setResult(undefined);
    window.scrollTo({ top: 0 });
  }
  if (result?.report && "kind" in result.report)
    return (
      <TextReport report={result.report} result={result} onReset={reset} />
    );
  return (
    <div className={s.workspace}>
      <header className={s.heading}>
        <div>
          <span className={s.eyebrow}>
            <BookOpenText size={16} />
            Writing analysis
          </span>
          <h1>Text analysis</h1>
          <p>Explore signs of AI writing in an English document.</p>
        </div>
        <Link className={s.secondary} href="/history">
          <History size={16} />
          View history
        </Link>
      </header>
      <div className={t.layout}>
        <section className={`${s.panel} ${t.entry}`}>
          <div className={t.toolbar}>
            <div className={t.modes}>
              <button
                disabled={busy}
                aria-pressed={mode === "paste"}
                onClick={() => {
                  setMode("paste");
                  setError("");
                }}
              >
                <TextCursorInput size={16} />
                Paste text
              </button>
              <button
                disabled={busy}
                aria-pressed={mode === "file"}
                onClick={() => {
                  setMode("file");
                  setError("");
                }}
              >
                <FileUp size={16} />
                Upload file
              </button>
            </div>
            {(mode === "paste" ? draft : file) && (
              <button
                className={s.link}
                disabled={busy}
                onClick={() => {
                  if (mode === "paste") setDraft("");
                  else setFile(null);
                  setError("");
                }}
              >
                <X size={15} />
                Clear
              </button>
            )}
          </div>
          {mode === "paste" ? (
            <>
              <div className={t.pad}>
                <textarea
                  aria-label="Document text"
                  spellCheck={false}
                  disabled={busy}
                  placeholder="Paste or type your writing here…"
                  value={draft}
                  onChange={(e) => {
                    setDraft(e.target.value);
                    setError("");
                  }}
                />
                <div className={t.counter}>
                  <strong>{words.toLocaleString()} words</strong>
                  <span>{characters.toLocaleString()} characters</span>
                  <span>{sentences} sentences</span>
                  <span>{paragraphs} paragraphs</span>
                </div>
              </div>
              <p className={t.hint}>
                {exceeded
                  ? "Use up to 12,000 words and 100,000 characters."
                  : words === 0
                    ? "Use 80 or more words for a decision. Up to 12,000 words."
                    : words < 80
                      ? "Short text will receive an inconclusive result."
                      : `About ${Math.ceil(words / 220)} min to read · English prose`}
              </p>
            </>
          ) : (
            <div
              {...getRootProps()}
              className={t.drop}
              data-active={isDragActive}
            >
              <input {...getInputProps({ "aria-label": "Upload document" })} />
              <FileText size={44} />
              <h2>
                {file
                  ? file.name
                  : isDragActive
                    ? "Drop to select"
                    : "Drop a document here"}
              </h2>
              <p>
                {file
                  ? `${(file.size / 1024).toFixed(1)} KiB`
                  : "TXT, text-based PDF or DOCX · Up to 5 MiB"}
              </p>
              <button className={s.secondary} onClick={open} disabled={busy}>
                {file ? "Replace document" : "Browse files"}
              </button>
              <small>
                Up to 12,000 words, 100,000 characters and 80 PDF pages.
              </small>
            </div>
          )}
          {error && (
            <p role="alert" className={s.error}>
              {error}
            </p>
          )}
          <button
            className={`${s.primary} ${t.run}`}
            disabled={busy || (mode === "paste" ? !words || exceeded : !file)}
            onClick={submit}
          >
            {busy ? (
              <>
                <LoaderCircle className={s.spin} size={19} />
                Analyzing document…
              </>
            ) : (
              <>
                <ScanText size={19} />
                Analyze text
              </>
            )}
          </button>
          {busy && (
            <p role="status">
              Processing all passages locally. Long documents can take a moment.
            </p>
          )}
          <div className={s.uploadFoot}>
            <LockKeyhole size={15} />
            Your document and report will be saved to your account.
          </div>
        </section>
        <aside className={`${s.panel} ${t.introduction}`}>
          <div aria-hidden="true" className={t.paper}>
            <div>
              {[78, 96, 84, 66, 95, 47].map((w, i) => (
                <span key={i} style={{ width: `${w}%` }} />
              ))}
            </div>
            <ScanText size={35} />
          </div>
          <h2>Inside your report</h2>
          <div className={s.features}>
            {features.map(([Icon, name, detail]) => (
              <div className={s.feature} key={name}>
                <span>
                  <Icon size={20} />
                </span>
                <div>
                  <h3>{name}</h3>
                  <p>{detail}</p>
                </div>
              </div>
            ))}
          </div>
        </aside>
      </div>
      {recent.length > 0 && (
        <section>
          <div className={s.row}>
            <h2>Recent text reports</h2>
            <Link className={s.link} href="/history">
              All history <ArrowUpRight size={16} />
            </Link>
          </div>
          <div className={s.recent}>
            {recent.map((row) => (
              <Link
                className={s.item}
                key={row.detection_id}
                href={`/history/text/${row.detection_id}`}
              >
                <FileText size={20} />
                <div>
                  <strong>{row.filename}</strong>
                  <small>
                    #{row.detection_id} ·{" "}
                    {row.prediction === "Fake"
                      ? "Likely AI"
                      : row.prediction === "Real"
                        ? "Likely human"
                        : "Inconclusive"}
                  </small>
                </div>
                <ChevronRight size={15} />
              </Link>
            ))}
          </div>
        </section>
      )}
      <p className={s.tip}>
        Use these estimates alongside drafts and editing history. Writing style
        alone cannot establish authorship.
      </p>
    </div>
  );
}
