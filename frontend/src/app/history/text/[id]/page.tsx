"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import AppShell from "@/components/layout/app-shell";
import TextReport from "@/components/upload/text-report";
import api, { getApiErrorMessage } from "@/lib/api";
import type { DetectionResponse } from "@/services/upload.service";

function SavedReport() {
  const { id } = useParams<{ id: string }>();
  const [result, setResult] = useState<DetectionResponse>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api
      .get<DetectionResponse>(`/detect/text/${encodeURIComponent(id)}`, {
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
  if (!result?.report || !("kind" in result.report))
    return (
      <p role="status" className="p-10 text-center text-slate-300">
        Opening text report…
      </p>
    );
  return <TextReport report={result.report} result={result} />;
}

export default function HistoryTextPage() {
  const { id } = useParams<{ id: string }>();
  return (
    <AppShell>
      <SavedReport key={id} />
    </AppShell>
  );
}
