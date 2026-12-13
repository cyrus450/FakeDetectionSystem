"use client";

import Link from "next/link";
import { useDropzone } from "react-dropzone";
import { useState, useEffect, useMemo } from "react";
import {
  ArrowUpRight,
  ChevronRight,
  FileDown,
  History,
  Images,
  Layers3,
  ScanFace,
  ScanLine,
  Upload,
  X,
  LoaderCircle,
  Sparkles,
  LockKeyhole,
} from "lucide-react";
import { useHistory } from "@/hooks/use-history";
import { useUpload } from "@/hooks/use-upload";
import ImageReport from "./image-report";
import s from "./image.module.css";

function ScanIllustration() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 240 154"
      width="240"
      height="154"
      className={s.art}
    >
      <defs>
        <linearGradient id="sky" x2="0.8" y2="1">
          <stop stopColor="#463c99" />
          <stop offset="1" stopColor="#102045" />
        </linearGradient>
        <linearGradient id="peak" x2="1" y2="0.65">
          <stop stopColor="#bcafff" />
          <stop offset="1" stopColor="#6458ee" />
        </linearGradient>
        <linearGradient id="scan" x2="0" y2="1">
          <stop stopColor="#64f1e0" stopOpacity="0" />
          <stop offset="1" stopColor="#64f1e0" stopOpacity="0.28" />
        </linearGradient>
        <clipPath id="frame">
          <rect x="51" y="26" width="138" height="102" rx="12" />
        </clipPath>
      </defs>
      <g transform="rotate(-12 120 77)">
        <rect
          x="47"
          y="23"
          width="138"
          height="102"
          rx="12"
          fill="#302763"
          stroke="#7265c1"
        />
      </g>
      <g clipPath="url(#frame)">
        <rect x="51" y="26" width="138" height="102" fill="url(#sky)" />
        <circle cx="151" cy="54" r="13" fill="#dbd2ff" />
        <path
          d="M38 101L87 55L140 106L165 79L200 109V141H38Z"
          fill="url(#peak)"
        />
        <path d="M38 113L85 86L108 105L139 78L204 122V145H38Z" fill="#3939a7" />
        <path d="M35 135L110 95L131 109L161 93L203 128Z" fill="#1a265a" />
        {Array.from({ length: 9 }, (_, i) => (
          <path
            key={i}
            d={`M${53 + i * 17} 25v99 M51 ${28 + i * 17}h138`}
            stroke="#b8baff"
            strokeWidth=".6"
            opacity=".22"
          />
        ))}
        <path d="M51 31H189V82H51Z" fill="url(#scan)" />
      </g>
      <rect
        x="51"
        y="26"
        width="138"
        height="102"
        rx="12"
        fill="none"
        stroke="#958aff"
        strokeWidth="1.5"
      />
      <g stroke="#72f1e1" strokeLinecap="round" fill="none" strokeWidth="2.4">
        <path d="M42 38V24Q42 17 49 17H64M176 17H191Q198 17 198 24V38M42 116V130Q42 137 49 137H64M176 137H191Q198 137 198 130V116" />
        <path d="M28 82H212" opacity=".15" strokeWidth="10" />
        <path d="M28 82H212" />
      </g>
      <circle cx="28" cy="82" r="3" fill="#aafff7" />
      <circle cx="212" cy="82" r="3" fill="#aafff7" />
    </svg>
  );
}

const features = [
  [
    Sparkles,
    "Origin and signatures",
    "Check trusted signatures, camera details and editing history.",
  ],
  [
    Layers3,
    "Visual evidence",
    "Explore the regional scan, camera noise and full-frame checks.",
  ],
  [
    ScanFace,
    "Face analysis",
    "Inspect detected faces, landmarks and image quality.",
  ],
  [
    FileDown,
    "Detailed exports",
    "Download a readable PDF or all measurements as JSON.",
  ],
] as const;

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
  const recent = history
    .filter((row) => row.report_available && row.media_type === "image")
    .slice(0, 3);
  if (result?.report && !("kind" in result.report))
    return (
      <ImageReport result={result} report={result.report} onReset={clear} />
    );
  return (
    <div className={s.workspace}>
      <header className={s.heading}>
        <div>
          <span className={s.eyebrow}>
            <ScanLine size={16} /> Vision V3 · Image forensics
          </span>
          <h1>Image analysis</h1>
          <p>Explore how a photo was captured, generated or edited.</p>
        </div>
        <Link className={s.secondary} href="/upload/image/review">
          <History size={16} /> Review past images
        </Link>
      </header>
      <div className={s.intro}>
        <section className={s.uploadCard} aria-label="Image upload">
          <div
            {...getRootProps()}
            className={s.drop}
            data-active={isDragActive}
          >
            <input {...getInputProps({ "aria-label": "Choose image" })} />
            {file ? (
              <>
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
                  <button
                    type="button"
                    aria-label="Remove file"
                    onClick={clear}
                    disabled={loading}
                  >
                    <X size={18} />
                  </button>
                </div>
                <strong className={s.filename}>{file.name}</strong>
                <p>
                  {(file.size / 1024 / 1024).toFixed(2)} MiB ·{" "}
                  {file.type.split("/")[1]?.toUpperCase()}
                </p>
                <div className={s.actions}>
                  <button
                    type="button"
                    className={s.secondary}
                    disabled={loading}
                    onClick={open}
                  >
                    Replace
                  </button>
                  <button
                    className={s.primary}
                    disabled={loading}
                    onClick={run}
                  >
                    {loading ? (
                      <>
                        <LoaderCircle className={s.spin} size={18} />
                        {progress < 100
                          ? `Uploading ${progress}%`
                          : "Analyzing…"}
                      </>
                    ) : (
                      <>
                        <ScanLine size={18} /> Analyze image
                      </>
                    )}
                  </button>
                </div>
                {loading && (
                  <p role="status">
                    Checking the image and preparing your report…
                  </p>
                )}
              </>
            ) : (
              <>
                <ScanIllustration />
                <h2>
                  {isDragActive ? "Release to preview" : "Drop an image here"}
                </h2>
                <p>JPEG, PNG or WebP · Up to 10 MiB and 25 MP</p>
                <button className={s.primary} onClick={open}>
                  <Upload size={18} /> Browse images
                </button>
              </>
            )}
          </div>
          {(issue || error) && (
            <p className={s.error} role="alert">
              {issue || error}
            </p>
          )}
          <div className={s.uploadFoot}>
            <LockKeyhole size={15} />{" "}
            {file
              ? "Analysis saves this image and its report to your account."
              : "Preview locally before you upload. Your report is saved to your account."}
          </div>
        </section>
        <aside className={s.panel}>
          <h2>Inside your report</h2>
          <div className={s.features}>
            {features.map(([Icon, title, detail]) => (
              <div key={title} className={s.feature}>
                <span>
                  <Icon size={20} />
                </span>
                <div>
                  <h3>{title}</h3>
                  <p>{detail}</p>
                </div>
              </div>
            ))}
          </div>
        </aside>
      </div>
      {recent.length > 0 ? (
        <section>
          <div className={s.row}>
            <h2>Recent image reports</h2>
            <Link href="/history" className={s.link}>
              All history <ArrowUpRight size={16} />
            </Link>
          </div>
          <div className={s.recent}>
            {recent.map((row) => (
              <Link
                key={row.detection_id}
                className={s.item}
                href={`/history/image/${row.detection_id}`}
              >
                <Images size={20} />
                <div>
                  <strong>{row.filename}</strong>
                  <small>
                    #{row.detection_id} · {row.image_label || row.prediction}
                  </small>
                </div>
                <ChevronRight size={16} />
              </Link>
            ))}
          </div>
        </section>
      ) : (
        <p className={s.tip}>
          For the clearest reading, choose the original photo. Screenshots,
          filters and repeated compression can change the result.
        </p>
      )}
    </div>
  );
}
