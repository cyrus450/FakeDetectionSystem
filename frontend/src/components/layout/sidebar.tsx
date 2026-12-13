"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BrainCircuit, ScanLine, FileText, History, LayoutDashboard, LogOut, ShieldCheck, Upload, X } from "lucide-react";

import { useAuth } from "@/hooks/use-auth";

const menus = [
  { title: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { title: "Upload", href: "/upload", icon: Upload },
  { title: "Image analysis", href: "/upload/image", icon: ScanLine },
  { title: "Text analysis", href: "/upload/text", icon: FileText },
  { title: "History", href: "/history", icon: History },
  { title: "Models", href: "/models", icon: BrainCircuit },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export default function Sidebar({ open, onClose }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { logout } = useAuth();

  function handleLogout() {
    logout();
    router.replace("/login");
  }

  return (
    <>
      {open && <button aria-label="Close navigation" className="fixed inset-0 z-40 bg-black/60 lg:hidden" onClick={onClose} />}
      <aside className={`fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-white/10 bg-[#060818] transition-transform lg:static lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5 sm:px-8 sm:py-8">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-blue-600"><ShieldCheck size={26} className="text-white" /></div>
            <div><h1 className="font-bold text-white">AI Authenticity</h1><p className="text-xs text-zinc-400">Detection Platform</p></div>
          </div>
          <button aria-label="Close navigation" className="text-zinc-400 lg:hidden" onClick={onClose}><X /></button>
        </div>
        <nav className="flex-1 space-y-2 overflow-y-auto px-4 py-5">
          {menus.map(({ title, href, icon: Icon }) => {
            const active = pathname === href || (href !== "/dashboard" && !(href === "/upload" && ["/upload/image", "/upload/text"].includes(pathname)) && pathname.startsWith(`${href}/`));
            return <Link key={href} href={href} onClick={onClose} className={`flex items-center gap-3 rounded-2xl px-4 py-3 font-medium ${active ? "bg-gradient-to-r from-violet-600 to-blue-600 text-white" : "text-zinc-400 hover:bg-zinc-900 hover:text-white"}`}><Icon size={20} />{title}</Link>;
          })}
        </nav>
        <div className="border-t border-white/10 p-4">
          <button onClick={handleLogout} className="flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left text-zinc-300 hover:bg-zinc-900 hover:text-white"><LogOut size={20} />Log out</button>
        </div>
      </aside>
    </>
  );
}
