"use client";

import { Suspense, useMemo, useState } from "react";
import { Search } from "lucide-react";
import { useSearchParams } from "next/navigation";

import Link from "next/link";
import AppShell from "@/components/layout/app-shell";
import HistoryTable from "@/components/history/history-table";
import { Button } from "@/components/ui/button";
import { useHistory } from "@/hooks/use-history";

export default function HistoryPage() {
  return <Suspense fallback={<AppShell><p className="py-16 text-center text-zinc-400">Loading detection history…</p></AppShell>}><HistoryContent /></Suspense>;
}

function HistoryContent() {
  const { history, loading, error, refreshHistory } = useHistory();
  const params = useSearchParams();
  const [query, setQuery] = useState(() => params.get("q") ?? "");
  const [mediaType, setMediaType] = useState("all");
  const [prediction, setPrediction] = useState("all");
  const scored=history.flatMap(row=>row.confidence==null?[]:[row.confidence]);
  const filtered = useMemo(() => history.filter((item) => {
    const term = query.trim().toLowerCase();
    return (!term || [item.filename, item.model_name, item.media_type, item.prediction].some((value) => value.toLowerCase().includes(term))) &&
      (mediaType === "all" || item.media_type === mediaType) &&
      (prediction === "all" || item.prediction.toLowerCase() === prediction);
  }), [history, mediaType, prediction, query]);

  return <AppShell><div className="space-y-6"><div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><h1 className="text-3xl font-bold text-white sm:text-4xl">Detection History</h1><p className="mt-2 text-zinc-400">Saved analyses and reports. <Link className="text-teal-300" href="/upload/image/review">Review past images →</Link></p></div><Button variant="outline" onClick={refreshHistory} disabled={loading}>Refresh</Button></div><div className="grid gap-3 rounded-2xl border border-white/10 bg-zinc-900/50 p-4 md:grid-cols-[1fr_auto_auto]"><label className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" size={18} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search files, models, or results" className="h-11 w-full rounded-xl border border-white/10 bg-zinc-950 pl-10 pr-3 text-white" /></label><select value={mediaType} onChange={(event) => setMediaType(event.target.value)} className="h-11 rounded-xl border border-white/10 bg-zinc-950 px-3"><option value="all">All media</option><option value="image">Images</option><option value="video">Videos</option><option value="audio">Audio</option><option value="text">Text</option></select><select value={prediction} onChange={(event) => setPrediction(event.target.value)} className="h-11 rounded-xl border border-white/10 bg-zinc-950 px-3"><option value="all">All results</option><option value="real">Authentic</option><option value="fake">Fake</option><option value="inconclusive">Inconclusive</option></select></div>{loading ? <p className="py-16 text-center text-zinc-400">Loading detection history…</p> : error ? <div className="rounded-2xl border border-red-500/20 bg-red-500/10 p-5 text-red-200">{error}<Button className="ml-4" size="sm" onClick={refreshHistory}>Retry</Button></div> : <><div className="grid grid-cols-2 gap-3 sm:grid-cols-4"><Summary label="Total" value={history.length} /><Summary label="Authentic" value={history.filter((item) => item.prediction.toLowerCase() === "real").length} /><Summary label="Fake" value={history.filter((item) => item.prediction.toLowerCase() === "fake").length} /><Summary label="Average model score" value={`${scored.length ? ((scored.reduce((sum, value) => sum + value, 0) / scored.length) * 100).toFixed(1) : "0"}%`} /></div><HistoryTable history={filtered} /></>}</div></AppShell>;
}

function Summary({ label, value }: { label: string; value: number | string }) {
  return <div className="rounded-2xl border border-zinc-800 bg-[#0b1220] p-4"><p className="text-sm text-zinc-400">{label}</p><p className="mt-1 text-2xl font-bold text-white">{value}</p></div>;
}
