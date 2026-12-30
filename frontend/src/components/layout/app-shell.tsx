"use client";

import { ReactNode, useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";

import DashboardLayout from "../dashboard/dashboard-layout";
import { useAuth } from "@/hooks/use-auth";

interface AppShellProps {
  children: ReactNode;
}

export function WorkspaceGate({ children }: AppShellProps) {
  const { user, loading, sessionExpired } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (loading || user) return;
    router.replace(sessionExpired ? "/login" : `/login?next=${encodeURIComponent(pathname)}`);
  }, [loading, pathname, router, sessionExpired, user]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#050816] text-zinc-400">
        Loading your workspace…
      </div>
    );
  }

  return <>{children}</>;
}

export default function AppShell({
  children,
  loading,
  refresh,
}: AppShellProps & {
  loading?: boolean;
  refresh?: () => void;
}) {
  return (
    <WorkspaceGate>
      <DashboardLayout loading={loading} refresh={refresh}>
        {children}
      </DashboardLayout>
    </WorkspaceGate>
  );
}
