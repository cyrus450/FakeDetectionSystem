"use client";

import { useState } from "react";

import { useDropzone } from "react-dropzone";
import {
  Info,
  FileUp,
  FileText,
  TextCursorInput,
  LoaderCircle,
  LockKeyhole,
  X,
  ScanText,
  ChartNoAxesCombined,
  Highlighter,
  FileLock2,
} from "lucide-react";
import api, { getApiErrorMessage } from "@/lib/api";
import { useHistory } from "@/hooks/use-history";
import type { DetectionResponse } from "@/services/upload.service";
import TextReport from "./text-report";
import s from "./image.module.css";
import Scene from "../workspace/scene";
import { Features, RecentReports } from "../workspace/report-links";
const features = [
  [
    Highlighter,
    "Passage highlights",
    "See how writing patterns change across the text.",
    "185,140,255",
  ],
  [ChartNoAxesCombined, "Model comparison", "Compare signals from each detector.", "66,217,255"],
  [FileLock2, "Private exports", "Save a full or redacted PDF or JSON report.", "96,228,192"],
] as const;
export default function TextWorkspace() {
  const [mode, setMode] = useState<"paste" | "file">("paste");
  const [draft, setDraft] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<DetectionResponse>();
  const { refreshHistory } = useHistory();
  const words = draft.trim() ? draft.trim().split(/\s+/).length : 0;
  const characters = Array.from(draft).length;
  const paragraphs = draft.trim() ? draft.trim().split(/\n\s*\n/).length : 0;
  const sentences = draft.trim() ? draft.trim().split(/(?<=[.!?])\s+|\n+/).length : 0;
  const exceeded = words > 12000 || characters > 100000;
  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    accept: {
      "text/plain": [".txt"],
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
    },
    multiple: false,
    disabled: busy,
    noClick: true,
    noKeyboard: true,
    maxSize: 5 * 1024 * 1024,
    minSize: 1,
    onDrop(files, invalid) {
      setFile(files[0] ?? null);
      setError(invalid.length ? "Choose one non-empty TXT, PDF or DOCX file up to 5 MiB." : "");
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
      if (!response.data.report || !("kind" in response.data.report)) throw Error("Missing report");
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
    return <TextReport report={result.report} result={result} onReset={reset} />;
  return (
    <div className="view" data-page="text">
      <section className="writing">
        <div className="panel editor" aria-busy={busy}>
          <div className="bar">
            <div className="segments" role="group" aria-label="Text input method">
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
                className="erase"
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
              <div className="paper">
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
                <div className="count">
                  <strong>{words.toLocaleString()} words</strong>
                  <span>{characters.toLocaleString()} characters</span>
                  <span>{sentences} sentences</span>
                  <span>{paragraphs} paragraphs</span>
                </div>
              </div>
            </>
          ) : (
            <div
              {...getRootProps()}
              className={isDragActive ? "doc drag" : "doc"}
              data-active={isDragActive}
            >
              <input {...getInputProps({ "aria-label": "Upload document" })} />
              <FileText size={44} />
              <h3>{file ? file.name : isDragActive ? "Drop to select" : "Drop a document here"}</h3>
              <p>
                {file
                  ? `${(file.size / 1024).toFixed(1)} KiB`
                  : "TXT, text-based PDF or DOCX · Up to 5 MiB"}
              </p>
              <button className="secondary" onClick={open} disabled={busy}>
                {file ? "Replace document" : "Browse files"}
              </button>
              <small>Up to 12,000 words, 100,000 characters and 80 PDF pages.</small>
            </div>
          )}
          {error && (
            <p role="alert" className="problem">
              {error}
            </p>
          )}
          <div className="bar bottom">
            <small
              className={
                mode === "paste" && (exceeded || (words > 0 && words < 80)) ? "hint warn" : "hint"
              }
            >
              {mode === "paste"
                ? exceeded
                  ? "Use up to 12,000 words and 100,000 characters."
                  : words === 0
                    ? "Use 80 or more words for a decision. Up to 12,000 words."
                    : words < 80
                      ? "Short text will receive an inconclusive result."
                      : `About ${Math.ceil(words / 220)} min to read · English prose`
                : "English prose · 80+ words recommended"}
            </small>
            <button
              className="mainButton"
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
          </div>
          {busy && (
            <p role="status">Processing all passages locally. Long documents can take a moment.</p>
          )}
        </div>
        <div className="panel textArt">
          <div className="bookScene">
            <Scene kind="book" />
          </div>
          <div className="textFeatures">
            <h3>Inside your report</h3>
            <Features items={features} />
          </div>
        </div>
      </section>
      <RecentReports media="text" />
      <div className="caption">
        <Info size={15} />
        Writing style alone cannot establish authorship. Use these estimates alongside drafts and
        editing history.
      </div>
      <div className="caption">
        <LockKeyhole size={15} />
        Your document and report will be saved to your account.
      </div>
    </div>
  );
}
