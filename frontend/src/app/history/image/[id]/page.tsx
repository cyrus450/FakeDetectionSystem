"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AppShell from "@/components/layout/app-shell";
import ImageReport from "@/components/upload/image-report";
import api, { getApiErrorMessage } from "@/lib/api";
import type { DetectionResponse } from "@/services/upload.service";

function SavedReport() {
  const { id } = useParams<{ id: string }>();
  const [result, setResult] = useState<DetectionResponse>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api
      .get<DetectionResponse>(`/detect/image/${encodeURIComponent(id)}`, {
        signal: controller.signal,
      })
      .then(({ data }) => {
        if (!controller.signal.aborted) setResult(data);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(getApiErrorMessage(e));
      });
    return () => controller.abort();
  }, [id]);
  if (error)
    return (
      <div role="alert" className="p-8 text-center text-slate-300">
        {error}{" "}
        <Link className="text-violet-300" href="/history">
          Return to history
        </Link>
      </div>
    );
  if (!result?.report || "kind" in result.report)
    return (
      <p role="status" className="p-10 text-center text-slate-300">
        Opening image report…
      </p>
    );
  return <ImageReport report={result.report} result={result} />;
}

export default function HistoryImagePage() {
  const { id } = useParams<{ id: string }>();
  return (
    <AppShell>
      <SavedReport key={id} />
    </AppShell>
  );
}
