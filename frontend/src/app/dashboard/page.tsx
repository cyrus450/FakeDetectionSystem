"use client";

import { useCallback, useEffect, useState } from "react";

import AppShell from "@/components/layout/app-shell";
import WelcomeBanner from "@/components/dashboard/welcome-banner";
import StatsGrid from "@/components/dashboard/stats-grid";
import QuickActions from "@/components/dashboard/quick-actions";
import RecentDetection from "@/components/dashboard/recent-detection";
import StatusPanel from "@/components/dashboard/status-panel";
import { Button } from "@/components/ui/button";
import DashboardService from "@/services/dashboard.service";
import { getApiErrorMessage } from "@/lib/api";
import type { DashboardData } from "@/types/dashboard";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setStats(await DashboardService.getStatistics());
    } catch (requestError) {
      setError(getApiErrorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const task = window.setTimeout(() => { void loadDashboard(); }, 0);
    return () => window.clearTimeout(task);
  }, [loadDashboard]);

  return <AppShell>{loading ? <LoadingState /> : error || !stats ? <FailureState error={error || "Dashboard data is unavailable."} retry={loadDashboard} /> : <div className="mx-auto max-w-[1550px] space-y-6"><div className="flex justify-end"><Button variant="outline" onClick={loadDashboard}>Refresh</Button></div><WelcomeBanner /><StatsGrid stats={stats} /><QuickActions /><RecentDetection detections={stats.recent_detections} /><StatusPanel status={stats.system_status} /></div>}</AppShell>;
}

function LoadingState() {
  return <div className="flex min-h-[60vh] items-center justify-center text-zinc-400">Loading dashboard…</div>;
}

function FailureState({ error, retry }: { error: string; retry: () => void }) {
  return <div className="flex min-h-[60vh] items-center justify-center"><div className="max-w-md rounded-2xl border border-red-500/20 bg-red-500/10 p-6 text-center"><h2 className="text-xl font-bold text-red-300">Dashboard unavailable</h2><p className="mt-2 text-zinc-300">{error}</p><Button className="mt-5" onClick={retry}>Try again</Button></div></div>;
}
