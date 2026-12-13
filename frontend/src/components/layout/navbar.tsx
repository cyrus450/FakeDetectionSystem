"use client";

import { FormEvent, useState } from "react";
import { Menu, Search, UserCircle2, X } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/hooks/use-auth";

const titles: Record<string, string> = { "/upload/image": "Image workspace", "/upload/text": "Text workspace", "/history/text/": "Saved report", "/history/image/": "Saved report", "/dashboard": "Dashboard", "/upload": "Upload", "/history": "History", "/models": "Models" };

export default function Navbar({ onOpenMenu }: { onOpenMenu: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const title = Object.entries(titles).find(([path]) => pathname.startsWith(path))?.[1] ?? "AI Authenticity";

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    router.push(query.trim() ? `/history?q=${encodeURIComponent(query.trim())}` : "/history");
  }

  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-[#050816]/95 backdrop-blur-xl">
      <div className="flex min-h-16 items-center gap-3 px-4 py-3 sm:px-6 lg:h-20 lg:px-8">
        <button aria-label="Open navigation" onClick={onOpenMenu} className="rounded-xl p-2 text-zinc-300 hover:bg-zinc-900 lg:hidden"><Menu /></button>
        <div className="min-w-0"><h1 className="truncate text-xl font-bold text-white sm:text-2xl">{title}</h1><p className="hidden text-sm text-zinc-400 sm:block">Welcome back, {user?.name ?? user?.email}</p></div>
        <form onSubmit={submit} className="relative ml-auto hidden max-w-xl flex-1 md:block">
          <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" size={18} />
          <input aria-label="Search detection history" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search history…" className="h-11 w-full rounded-xl border border-white/10 bg-zinc-900 pl-10 pr-10 text-white outline-none focus:border-violet-500" />
          {query && <button type="button" aria-label="Clear search" onClick={() => setQuery("")} className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400"><X size={16} /></button>}
        </form>
        <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-zinc-900 px-2 py-1.5 sm:px-3"><UserCircle2 className="text-blue-400" size={28} /><span className="hidden max-w-36 truncate text-sm text-zinc-200 sm:block">{user?.name ?? user?.email}</span></div>
      </div>
    </header>
  );
}
