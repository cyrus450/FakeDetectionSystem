"use client";

import { useCallback, useEffect, useState } from "react";

import AppShell from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { getApiErrorMessage } from "@/lib/api";
import ModelsService from "@/services/models.service";
import type { ModelsResponse } from "@/types/model";

export default function ModelsPage() {
  const [data, setData] = useState<ModelsResponse | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await ModelsService.getModels());
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    const task = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(task);
  }, [load]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-white">Models</h1>
            <p className="mt-2 text-zinc-400">
              Live model information reported by the backend.
            </p>
          </div>
          <Button variant="outline" onClick={load} disabled={loading}>
            Refresh
          </Button>
        </div>
        {loading ? (
          <p className="py-16 text-center text-zinc-400">
            Loading model status…
          </p>
        ) : error ? (
          <div className="rounded-2xl border border-red-500/20 bg-red-500/10 p-5 text-red-200">
            {error}
          </div>
        ) : !data?.models.length ? (
          <div className="rounded-2xl border border-dashed border-zinc-700 p-10 text-center text-zinc-400">
            No model status is currently available from the backend.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.models.map((model) => (
              <article
                key={model.id}
                className="rounded-2xl border border-white/10 bg-zinc-900/60 p-5"
              >
                <div className="flex items-start justify-between gap-4">
                  <h2 className="min-w-0 [overflow-wrap:anywhere] font-semibold text-white">
                    {model.name}
                  </h2>
                  <span
                    className={`rounded-full px-3 py-1 text-xs ${model.loaded ? "bg-emerald-500/15 text-emerald-300" : "bg-zinc-700 text-zinc-300"}`}
                  >
                    {model.loaded ? "Loaded" : "Unavailable"}
                  </span>
                </div>
                <dl className="mt-5 space-y-2 text-sm">
                  <Row label="Modality" value={model.media_type} />
                  <Row label="Architecture" value={model.architecture} />
                  <Row label="Device" value={model.device || "Not provided"} />
                  <Row label="Version" value={model.version} />
                </dl>
                {(model.media_type === "image" || model.media_type === "text") && (
                  <p className="mt-4 text-sm text-slate-400">
                    {model.task} · {model.description}
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3 text-zinc-400">
      <dt>{label}</dt>
      <dd className="min-w-0 text-right text-zinc-200 [overflow-wrap:anywhere]">
        {value}
      </dd>
    </div>
  );
}
