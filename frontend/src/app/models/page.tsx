"use client";

import { useCallback, useEffect, useState } from "react";

import AppShell from "@/components/layout/app-shell";
import ModelExplorer from "@/components/workspace/model-explorer";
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
    <AppShell loading={loading} refresh={load}>
      {loading ? (
        <p className="emptyMessage" role="status">
          Loading model status…
        </p>
      ) : error ? (
        <div className="problem" role="alert">
          {error}
        </div>
      ) : !data?.models.length ? (
        <p className="emptyMessage">No model status is currently available from the backend.</p>
      ) : (
        <ModelExplorer models={data.models} />
      )}
    </AppShell>
  );
}
