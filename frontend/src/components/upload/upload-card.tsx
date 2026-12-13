"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { useDropzone, type Accept, type FileRejection } from "react-dropzone";
import { CheckCircle2, File, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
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
  text: { "text/plain": [".txt"], "application/pdf": [".pdf"], "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"] },
};

const ALL_ACCEPTS: Accept = Object.assign({}, ...Object.values(ACCEPTS));

export default function UploadCard({ modality }: { modality?: UploadModality }) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectionError, setSelectionError] = useState("");
  const { upload, loading, progress, error, result, reset } = useUpload();
  const { refreshHistory } = useHistory();

  const onDrop = useCallback((files: File[]) => {
    const documentTooLarge = files[0] && /\.(txt|pdf|docx)$/i.test(files[0].name) && files[0].size > 5 * 1024 * 1024;
    setSelectionError(documentTooLarge ? "Choose a text document up to 5 MiB." : "");
    setSelectedFile(documentTooLarge ? null : files[0] ?? null);
    reset();
  }, [reset]);
  const onDropRejected = useCallback((rejections: FileRejection[]) => {
    reset();
    setSelectedFile(null);
    setSelectionError(rejections[0]?.errors[0]?.message ?? "That file is not supported on this page.");
  }, [reset]);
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

  if (result?.report && "kind" in result.report) return <TextReport result={result} report={result.report} onReset={startOver} />;
  if (result?.report && !("kind" in result.report)) return <ImageReport result={result} report={result.report} onReset={startOver} />;

  const activeError = selectionError || error;
  const heading = modality ? `${modality[0].toUpperCase()}${modality.slice(1)} upload` : "Quick upload";

  return (
    <div className="rounded-3xl border border-white/10 bg-zinc-900 p-4 sm:p-6 lg:p-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between"><div><h2 className="text-2xl font-bold text-white">{heading}</h2><p className="mt-2 text-zinc-400">Select a file, review it, then start an authenticated AI analysis.</p></div>{selectedFile && <Button variant="outline" onClick={startOver} disabled={loading}>Remove file</Button>}</div>
      {!modality && <Link href="/upload/image" className="mt-4 inline-flex text-sm font-semibold text-violet-300 hover:text-white">Open image analysis →</Link>}
      {!modality && <Link href="/upload/text" className="mt-4 ml-4 inline-flex text-sm font-semibold text-teal-300 hover:text-white">Open text analysis →</Link>}
      <div {...getRootProps()} className={`mt-6 rounded-2xl border-2 border-dashed p-6 text-center sm:p-10 ${isDragActive ? "border-violet-500 bg-violet-500/10" : "border-zinc-700 bg-zinc-950 hover:border-violet-500"}`}>
        <input {...getInputProps()} />
        <Upload className="mx-auto h-10 w-10 text-violet-400" />
        <h3 className="mt-4 text-xl font-semibold text-white">{selectedFile ? "File selected" : "Drag and drop a file"}</h3>
        <p className="mt-2 text-sm text-zinc-400">Maximum size: {modality === "image" ? "10 MiB · JPEG, PNG or WebP" : "100 MB · Text documents up to 5 MiB"}</p>
        <Button type="button" size="lg" className="mt-5" onClick={(event) => { event.stopPropagation(); open(); }} disabled={loading}>Browse files</Button>
        {selectedFile && <div className="mt-6 space-y-5 text-left"><div className="flex items-center gap-2 text-emerald-400"><CheckCircle2 size={20} />{selectedFile.name}</div><UploadPreview file={selectedFile} /><FileInfo file={selectedFile} /></div>}
      </div>
      {activeError && <div className="mt-5"><ValidationMessage message={activeError} /></div>}
      {loading && <div className="mt-5"><UploadProgress loading={loading} progress={progress} /></div>}
      {selectedFile && !result && <Button size="lg" className="mt-5 w-full" disabled={loading} onClick={analyze}><File className="mr-2 h-4 w-4" />Analyze file</Button>}
      {result && <div className="mt-6 space-y-4"><UploadResult result={result} filename={selectedFile?.name} mediaType={modality} /><div className="flex flex-wrap gap-3"><Button onClick={startOver}>Upload another</Button><Button asChild variant="outline"><Link href="/history">View history</Link></Button></div></div>}
    </div>
  );
}
