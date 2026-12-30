import { BrainCircuit, ScanLine, FileText, History, LayoutDashboard, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";

export const menus = [
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { title: "Upload", href: "/upload", icon: Upload },
  { title: "Image analysis", href: "/upload/image", icon: ScanLine },
  { title: "Text analysis", href: "/upload/text", icon: FileText },
  { title: "History", href: "/history", icon: History },
  { title: "Models", href: "/models", icon: BrainCircuit },
];

export function historyUrl(query: string) {
  return query.trim() ? `/history?q=${encodeURIComponent(query.trim())}` : "/history";
}

export function useWorkspaceLogout() {
  const router = useRouter();
  const { logout } = useAuth();

  return function handleLogout() {
    logout();
    router.replace("/login");
  };
}
