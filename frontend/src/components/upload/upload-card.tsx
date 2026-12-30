"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { useDropzone, type Accept, type FileRejection } from "react-dropzone";
import { CheckCircle2, File, Upload, History, Mic, Film, X } from "lucide-react";
import Image from "next/image";
import Flow from "../dashboard/flow";
import QuickActions from "../dashboard/quick-actions";
import dashboard from "../dashboard/dashboard.module.css";
import Scene from "../workspace/scene";
import { RecentReports } from "../workspace/report-links";
import FileInfo from "@/components/upload/file-info";
import UploadPreview from "@/components/upload/upload-preview";
import UploadProgress from "@/components/upload/upload-progress";
import TextReport from "./text-report";
import ImageReport from "./image-report";
import UploadResult from "@/components/upload/upload-result";
import ValidationMessage from "@/components/upload/validation-message";
import { useHistory } from "@/hooks/use-history";
import { useUpload } from "@/hooks/use-upload";
import { MAX_UPLOAD_SIZE } from "@/lib/constants";
import type { UploadModality } from "@/services/upload.service";

const ACCEPTS: Record<UploadModality, Accept> = {
  image: { "image/jpeg": [".jpg", ".jpeg"], "image/png": [".png"], "image/webp": [".webp"] },
  video: { "video/mp4": [".mp4"], "video/quicktime": [".mov"], "video/x-msvideo": [".avi"] },
  audio: { "audio/mpeg": [".mp3"], "audio/wav": [".wav"], "audio/x-wav": [".wav"] },
  text: {
    "text/plain": [".txt"],
    "application/pdf": [".pdf"],
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
  },
};

const ALL_ACCEPTS: Accept = Object.assign({}, ...Object.values(ACCEPTS));

export default function UploadCard({ modality }: { modality?: UploadModality }) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectionError, setSelectionError] = useState("");
  const { upload, loading, progress, error, result, reset } = useUpload();
  const { refreshHistory } = useHistory();

  const onDrop = useCallback(
    (files: File[]) => {
      const documentTooLarge =
        files[0] && /\.(txt|pdf|docx)$/i.test(files[0].name) && files[0].size > 5 * 1024 * 1024;
      setSelectionError(documentTooLarge ? "Choose a text document up to 5 MiB." : "");
      setSelectedFile(documentTooLarge ? null : (files[0] ?? null));
      reset();
    },
    [reset],
  );
  const onDropRejected = useCallback(
    (rejections: FileRejection[]) => {
      reset();
      setSelectedFile(null);
      setSelectionError(
        rejections[0]?.errors[0]?.message ?? "That file is not supported on this page.",
      );
    },
    [reset],
  );
  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop,
    onDropRejected,
    noClick: true,
    noKeyboard: true,
    multiple: false,
    disabled: loading,
    maxSize: modality === "image" ? 10 * 1024 * 1024 : MAX_UPLOAD_SIZE,
    accept: modality ? ACCEPTS[modality] : ALL_ACCEPTS,
  });

  async function analyze() {
    if (!selectedFile) return;
    const response = await upload(selectedFile, modality);
    if (response) await refreshHistory();
  }

  function startOver() {
    setSelectedFile(null);
    setSelectionError("");
    reset();
  }

  if (result?.report && "kind" in result.report)
    return <TextReport result={result} report={result.report} onReset={startOver} />;
  if (result?.report && !("kind" in result.report))
    return <ImageReport result={result} report={result.report} onReset={startOver} />;

  const activeError = selectionError || error;
  const video = modality === "video",
    audio = modality === "audio";
  return (
    <>
      <div className="view">
        <section
          {...getRootProps()}
          className={
            "visual imageHero" + (isDragActive ? " drag" : "") + (selectedFile ? " picked" : "")
          }
        >
          <input {...getInputProps({ "aria-label": "Choose file" })} />
          {video ? (
            <div className="filmArt">
              <Image width={680} height={450} src="/auth/cinema.webp" alt="" loading="eager" unoptimized />
            </div>
          ) : audio ? (
            <div className="filmArt">
              <Flow variant="audio" />
            </div>
          ) : (
            <Scene kind="scan" index={1} className="stars" />
          )}
          <div className="introText">
            <div className="eyebrow">
              {video ? (
                <>
                  <Film size={16} /> Video frames
                </>
              ) : audio ? (
                <>
                  <Mic size={16} />
                  Audio signals
                </>
              ) : (
                <>
                  <Upload size={16} /> Quick upload
                </>
              )}
            </div>
            <h2>
              {isDragActive ? (
                "Drop to select"
              ) : selectedFile ? (
                "File selected"
              ) : (
                <>
                  Drop a <em>{video ? "video" : audio ? "recording" : "file"}</em> here
                </>
              )}
            </h2>
            {selectedFile ? (
              <p className="pickedName">
                <CheckCircle2 size={18} />
                {selectedFile.name}
              </p>
            ) : (
              <p>
                {video
                  ? "Check a video for signs of manipulation."
                  : audio
                    ? "Check a recording for signs of synthetic speech."
                    : "Check images, video, audio and text for signs of AI generation."}
              </p>
            )}
            <div className="formats">
              {video
                ? "MP4, MOV or AVI · Up to 100 MB"
                : audio
                  ? "MP3 or WAV · Up to 100 MB"
                  : "Up to 100 MB · Images up to 10 MiB · Documents up to 5 MiB"}
            </div>
            <div className="actions">
              <button
                type="button"
                className="mainButton"
                onClick={(event) => {
                  event.stopPropagation();
                  open();
                }}
                disabled={loading}
              >
                <Upload size={17} /> Browse files
              </button>
              {selectedFile ? (
                <button onClick={startOver} disabled={loading}>
                  <X size={16} /> Remove file
                </button>
              ) : (
                <Link href="/history">
                  <History size={16} />
                  History
                </Link>
              )}
            </div>
          </div>
        </section>
      </div>
      {selectedFile && (
        <div className="mediaPreview">
          <UploadPreview file={selectedFile} />
          <FileInfo file={selectedFile} />
        </div>
      )}
      {activeError && (
        <div role="alert" className="mt-4">
          <ValidationMessage type="error" message={activeError} />
        </div>
      )}
      {loading && (
        <div role="status" className="mt-4">
          <UploadProgress loading={loading} progress={progress} />
        </div>
      )}
      {selectedFile && !result && (
        <div className="view">
          <button className="mainButton analyzeFile" disabled={loading} onClick={analyze}>
            <File size={16} /> Analyze file
          </button>
        </div>
      )}
      {result && (
        <div className="mediaPreview">
          <UploadResult result={result} filename={selectedFile?.name} mediaType={modality} />
          <div className="view">
            <div className="actions">
              <button onClick={startOver}>Upload another</button>
              <Link href="/history">View history</Link>
            </div>
          </div>
        </div>
      )}
      <div className={dashboard.dashboard}>
        <QuickActions />
      </div>
      <div className="view">
        <RecentReports media="image" />
      </div>
    </>
  );
}
