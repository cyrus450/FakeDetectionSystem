"use client";

import { useCallback, useEffect, useState } from "react";

import { WorkspaceGate } from "@/components/layout/app-shell";
import WelcomeBanner from "@/components/dashboard/welcome-banner";
import StatsGrid from "@/components/dashboard/stats-grid";
import QuickActions from "@/components/dashboard/quick-actions";
import RecentDetection from "@/components/dashboard/recent-detection";
import StatusPanel from "@/components/dashboard/status-panel";
import DashboardLayout from "@/components/dashboard/dashboard-layout";
import s from "@/components/dashboard/dashboard.module.css";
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
    const task = window.setTimeout(() => {
      void loadDashboard();
    }, 0);
    return () => window.clearTimeout(task);
  }, [loadDashboard]);

  return (
    <WorkspaceGate>
      <DashboardLayout loading={loading} refresh={loadDashboard}>
        {loading ? (
          <div role="status" className={s.loading}>
            <span className="sr-only">Loading dashboard…</span>
            <div />
            <div />
            <div />
          </div>
        ) : error || !stats ? (
          <section className={s.failure} role="alert">
            <h2>Dashboard unavailable</h2>
            <p>{error || "Dashboard data is unavailable."}</p>
            <button onClick={loadDashboard}>Try again</button>
          </section>
        ) : (
          <>
            <Overview stats={stats} />
            <RecentDetection detections={stats.recent_detections} />
            <StatusPanel status={stats.system_status} />
          </>
        )}
      </DashboardLayout>
    </WorkspaceGate>
  );
}

function Overview({ stats }: { stats: DashboardData }) {
  const [mode, setMode] = useState(0);
  return (
    <>
      <WelcomeBanner mode={mode} />
      <StatsGrid stats={stats} />
      <QuickActions stats={stats} select={setMode} />
    </>
  );
}
