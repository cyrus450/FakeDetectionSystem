"use client";

import {
  CircleHelp,
  ShieldAlert,
  ShieldCheck,
  BrainCircuit,
  FolderOpen,
  Hash,
} from "lucide-react";


import Card from "@/components/ui/card";

import { DetectionResponse } from "@/services/upload.service";

interface UploadResultProps {
  result: DetectionResponse;
  filename?: string;
  mediaType?: string;
}

export default function UploadResult({
  result,
  filename,
  mediaType,
}: UploadResultProps) {

  const review = result.prediction.toLowerCase() === "inconclusive";
  const isFake =
    result.prediction.toLowerCase() === "fake";

  return (

    <Card
      aria-label="Analysis result"
      hover={false}
      glow
      className="space-y-8"
    >

      <div className="flex flex-wrap items-center gap-4">

        <div
          className={`flex h-16 w-16 items-center justify-center rounded-2xl ${
            review ? "bg-amber-500/15" : isFake
              ? "bg-red-500/15"
              : "bg-emerald-500/15"
          }`}
        >

          {review ? <CircleHelp size={34} className="text-amber-400" /> : isFake ? (

            <ShieldAlert
              size={34}
              className="text-red-400"
            />

          ) : (

            <ShieldCheck
              size={34}
              className="text-emerald-400"
            />

          )}

        </div>

        <div>

          <h2 className="text-xl font-bold text-white sm:text-3xl">

            {review ? "Inconclusive · manual review" : isFake
              ? "Fake Content Detected"
              : "Authentic Content"}

          </h2>

          <p className="mt-2 text-[#b5c7e5]">

            AI analysis completed successfully.

          </p>

        </div>

      </div>

      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">

        <div className="rounded-2xl border border-white/10 bg-[#101c36]/70 p-5">

          <p className="text-sm text-[#b5c7e5]">
            Prediction
          </p>

          <h3
            className={`mt-3 text-2xl font-bold ${
              review ? "text-amber-400" : isFake
                ? "text-red-400"
                : "text-emerald-400"
            }`}
          >
            {result.prediction}
          </h3>

        </div>

        <div className="rounded-2xl border border-white/10 bg-[#101c36]/70 p-5">

          <div className="flex items-center gap-2">

            <BrainCircuit
              size={18}
              className="text-blue-400"
            />

            <span className="text-sm text-[#b5c7e5]">

              Confidence

            </span>

          </div>

          <h3 className="mt-3 text-2xl font-bold text-white">

            {result.confidence==null?"Signed declaration":(result.confidence * 100).toFixed(2)+"%"}

          </h3>

        </div>

        <div className="rounded-2xl border border-white/10 bg-[#101c36]/70 p-5">

          <div className="flex items-center gap-2">

            <Hash
              size={18}
              className="text-yellow-400"
            />

            <span className="text-sm text-[#b5c7e5]">

              Upload ID

            </span>

          </div>

          <h3 className="mt-3 text-xl font-bold text-white">

            #{result.upload_id}

          </h3>

        </div>

        <div className="rounded-2xl border border-white/10 bg-[#101c36]/70 p-5">

          <div className="flex items-center gap-2">

            <FolderOpen
              size={18}
              className="text-cyan-400"
            />

            <span className="text-sm text-[#b5c7e5]">

              Detection ID

            </span>

          </div>

          <h3 className="mt-3 text-xl font-bold text-white">

            #{result.detection_id}

          </h3>

        </div>

      </div>

      {!result.report && <div className="rounded-2xl border border-white/10 bg-[#101c36]/70 p-5">

        <p className="text-sm text-[#a5b7d6]">

          Stored File

        </p>

        <p className="mt-2 break-all text-white">

          {result.file_path}

        </p>

      </div>}

      <div className="grid gap-4 text-sm text-[#b5c7e5] [overflow-wrap:anywhere] sm:grid-cols-2">
        <p><span className="text-[#a5b7d6]">File:</span> {filename ?? "Uploaded file"}</p>
        <p><span className="text-[#a5b7d6]">Media:</span> {result.media_type ?? mediaType ?? "Not provided"}</p>
        <p><span className="text-[#a5b7d6]">Model:</span> {result.model_name ?? "Not provided"}</p>
      </div>



    </Card>

  );

}
