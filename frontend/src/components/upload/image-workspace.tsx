"use client";

import Link from "next/link";
import { useDropzone } from "react-dropzone";
import { useState, useEffect, useMemo } from "react";
import {
  Aperture,
  ShieldCheck,
  FileDown,
  History,
  Layers,
  Layers3,
  ScanFace,
  ScanLine,
  Upload,
  X,
  LoaderCircle,
  Info,
  LockKeyhole,
} from "lucide-react";
import { useHistory } from "@/hooks/use-history";
import { useUpload } from "@/hooks/use-upload";
import ImageReport from "./image-report";
import s from "./image.module.css";

import Scene from "../workspace/scene";
import { Features, RecentReports } from "../workspace/report-links";
const features = [
  [
    ShieldCheck,
    "Origin & signatures",
    "Camera details, editing history and signed records.",
    "51,226,251",
  ],
  [Layers, "Visual evidence", "Image regions, camera noise and full-frame checks.", "139,144,255"],
  [ScanFace, "Face analysis", "Faces, landmarks and image quality.", "76,181,255"],
  [FileDown, "Report exports", "A readable PDF or all measurements in JSON.", "192,138,255"],
] as const;

const artworks = [
  [ScanFace, "Portrait scan"],
  [Layers3, "Depth layers"],
  [Aperture, "Lens"],
] as const;
function Scanner() {
  const [index, select] = useState(0);
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      try {
        const next = Number(sessionStorage.getItem("scanner-visit")) % artworks.length || 0;
        sessionStorage.setItem("scanner-visit", String(next + 1));
        select(next);
      } catch {
        /* The controls still work without browser storage. */
      }
    });
    return () => cancelAnimationFrame(frame);
  }, []);
  return (
    <>
      <Scene kind="scan" index={index} className="stars" />
      <button
        className="artSwitch"
        aria-label="Next scanner artwork"
        onClick={() => select((index + 1) % artworks.length)}
      />
      <div className="artControl" role="group" aria-label="Scanner artwork">
        {artworks.map(([Icon, title], i) => (
          <button
            key={title}
            title={title}
            aria-label={title}
            aria-pressed={i === index}
            onClick={() => select(i)}
          >
            <Icon size={16} />
          </button>
        ))}
      </div>
    </>
  );
}

export default function ImageWorkspace() {
  const [file, setFile] = useState<File | null>(null);
  const [issue, setIssue] = useState("");
  const { history, refreshHistory } = useHistory();
  const { upload, loading, progress, error, result, reset } = useUpload();
  const url = useMemo(() => (file ? URL.createObjectURL(file) : ""), [file]);
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  function clear() {
    setIssue("");
    setFile(null);
    reset();
  }
  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    multiple: false,
    noClick: true,
    noKeyboard: true,
    disabled: loading,
    maxSize: 10 * 1024 * 1024,
    accept: {
      "image/jpeg": [".jpg", ".jpeg"],
      "image/png": [".png"],
      "image/webp": [".webp"],
    },
    onDrop: (files, rejected) => {
      clear();
      if (rejected.length) {
        const code = rejected[0].errors[0].code;
        setIssue(
          code === "file-too-large"
            ? "Image exceeds the 10 MiB limit."
            : code === "too-many-files"
              ? "Choose one image at a time."
              : "Choose a JPEG, PNG or WebP image.",
        );
      } else if (files[0]) setFile(files[0]);
    },
  });
  async function run() {
    if (!file || loading) return;
    if (await upload(file, "image")) void refreshHistory();
  }
  if (result?.report && !("kind" in result.report))
    return <ImageReport result={result} report={result.report} onReset={clear} />;
  return (
    <>
      {file ? (
        <section className={s.workspace} aria-label="Image preview">
          <div className={s.uploadCard}>
            <div {...getRootProps()} className={s.drop} data-active={isDragActive}>
              <input {...getInputProps({ "aria-label": "Choose image" })} />
              <div className={s.selected}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={url}
                  alt={file.name}
                  onError={() => {
                    setIssue("Unreadable or corrupted image.");
                    setFile(null);
                  }}
                  onLoad={(ev) => {
                    const img = ev.currentTarget;
                    if (img.naturalWidth * img.naturalHeight > 25000000) {
                      setFile(null);
                      setIssue("Image exceeds the 25 megapixel limit.");
                    }
                  }}
                />
                {loading && <div className={s.scanner} />}
                <button type="button" aria-label="Remove file" onClick={clear} disabled={loading}>
                  <X size={18} />
                </button>
              </div>
              <strong className={s.filename}>{file.name}</strong>
              <p>
                {(file.size / 1024 / 1024).toFixed(2)} MiB ·{" "}
                {file.type.split("/")[1]?.toUpperCase()}
              </p>
              <div className={s.actions}>
                <button type="button" className={s.secondary} disabled={loading} onClick={open}>
                  Replace
                </button>
                <button className={s.primary} disabled={loading} onClick={run}>
                  {loading ? (
                    <>
                      <LoaderCircle className={s.spin} size={18} />
                      {progress < 100 ? `Uploading ${progress}%` : "Analyzing…"}
                    </>
                  ) : (
                    <>
                      <ScanLine size={18} /> Analyze image
                    </>
                  )}
                </button>
              </div>
              {loading && <p role="status">Checking the image and preparing your report…</p>}
            </div>
            <div className={s.uploadFoot}>
              <LockKeyhole size={15} />
              Analysis saves this image and its report to your account.
            </div>
            <Link className={s.link} href="/upload/image/review">
              <History size={16} /> Review past images
            </Link>
          </div>
        </section>
      ) : (
        <div className="view">
          <section
            {...getRootProps()}
            className={"visual imageHero" + (isDragActive ? " drag" : "")}
            aria-label="Image upload"
          >
            <input {...getInputProps({ "aria-label": "Choose image" })} />
            <Scanner />
            <div className="introText">
              <div className="eyebrow">
                <ScanLine size={16} /> Vision v3 <span>·</span> Image forensics
              </div>
              <h2>
                {isDragActive ? (
                  "Release to preview"
                ) : (
                  <>
                    Drop an <em>image</em> here
                  </>
                )}
              </h2>
              <p>Check how a photo was captured, generated or edited.</p>
              <div className="formats">
                JPEG, PNG or WebP <b>·</b> Up to 10 MiB and 25 MP
              </div>
              <div className="actions">
                <button className="mainButton" onClick={open}>
                  <Upload size={17} />
                  Browse images
                </button>
                <Link href="/upload/image/review">
                  <History size={16} />
                  Review past images
                </Link>
              </div>
              <small className="legal">
                <LockKeyhole size={14} /> Preview locally before uploading.
              </small>
            </div>
          </section>
        </div>
      )}
      <div className="view">
        {(issue || error) && (
          <p className="problem" role="alert">
            {issue || error}
          </p>
        )}
        <div className="sec">
          <h3>Inside your report</h3>
        </div>
        <section className="four">
          <Features items={features} />
        </section>
        <RecentReports media="image" />
        {!history.some((row) => row.media_type === "image" && row.report_available) && (
          <p className="caption">
            <Info size={15} />
            For the clearest reading, choose the original photo. Screenshots, filters and repeated
            compression can change the result.
          </p>
        )}
      </div>
    </>
  );
}
