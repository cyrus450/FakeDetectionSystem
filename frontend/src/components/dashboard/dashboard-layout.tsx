"use client";

import {
  useEffect,
  useRef,
  useState,
  useLayoutEffect,
  type FormEvent,
  type ReactNode,
} from "react";
import { ArrowRight, LogOut, Menu, RefreshCw, Search, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { historyUrl, menus, useWorkspaceLogout } from "@/components/layout/navigation";
import { waterPop, clearPops } from "./water-pop";
import Flow from "./flow";
import s from "./dashboard.module.css";

import "../workspace/studio.css";

const titles: Record<string, string> = {
  "/upload/audio": "Audio analysis",
  "/upload/video": "Video analysis",
  "/upload/image/review": "Image review",
};

function currentMenu(path: string) {
  return menus.filter(({ href }) => path === href || path.startsWith(href + "/")).at(-1);
}

function Sidebar({ close }: { close?: () => void }) {
  const active = currentMenu(usePathname())?.href;
  const logout = useWorkspaceLogout();
  const gradient = close ? "drawer-shield" : "dashboard-shield";
  return (
    <aside className={s.sidebar}>
      <div className={s.brand}>
        <ShieldCheck size={38} strokeWidth={1.75} stroke={"url(#" + gradient + ")"} aria-hidden>
          <defs>
            <linearGradient id={gradient} x2=".78" y2="1">
              <stop stopColor="#31faff" />
              <stop offset=".53" stopColor="#54adff" />
              <stop offset="1" stopColor="#b18aff" />
            </linearGradient>
          </defs>
        </ShieldCheck>
        <div>
          Multi-Modal AI<small>Fake Detection System</small>
        </div>
        {close && (
          <button aria-label="Close navigation" onClick={close}>
            <X size={19} />
          </button>
        )}
      </div>
      <nav aria-label="Main navigation">
        {menus.map(({ title, href, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={href === active ? "page" : undefined}
            className={href === active ? s.chosen : undefined}
            onClick={close}
          >
            <Icon size={19} />
            {title}
          </Link>
        ))}
      </nav>
      <div className={s.sideArt}>
        <Flow variant="side" />
      </div>
      <button className={s.logout} onClick={logout}>
        <LogOut size={18} />
        Log out
      </button>
    </aside>
  );
}

function HistorySearch() {
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  const router = useRouter();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    router.push(historyUrl(query));
  }
  function close() {
    setExpanded(false);
    toggle.current?.focus();
  }
  useEffect(() => {
    if (expanded) input.current?.focus();
  }, [expanded]);
  return (
    <>
      <button
        className={s.searchToggle}
        ref={toggle}
        aria-expanded={expanded}
        aria-label="Search history"
        onClick={() => setExpanded(!expanded)}
      >
        <Search size={18} />
      </button>
      <form
        role="search"
        className={s.search}
        data-open={expanded}
        onSubmit={submit}
        onKeyDown={(e) => {
          if (e.key === "Escape" && expanded) close();
        }}
      >
        <Search size={17} aria-hidden />
        <input
          ref={input}
          type="text"
          inputMode="search"
          placeholder="Search history…"
          aria-label="Search detection history"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {query && (
          <button
            type="button"
            aria-label="Clear search"
            onClick={() => {
              setQuery("");
              input.current?.focus();
            }}
          >
            <X size={16} />
          </button>
        )}
        <button className={s.searchSubmit} type="submit" aria-label="Search">
          <ArrowRight size={18} />
        </button>
        <button className={s.searchClose} type="button" onClick={close} aria-label="Close search">
          <X size={18} />
        </button>
      </form>
    </>
  );
}

interface LayoutProps {
  children: ReactNode;
  loading?: boolean;
  refresh?: () => void;
}
export default function DashboardLayout({ children, loading, refresh }: LayoutProps) {
  const path = usePathname();
  const title = path.startsWith("/history/")
    ? "Saved report"
    : (titles[path] ?? currentMenu(path)?.title);
  useLayoutEffect(() => clearPops, [path]);
  const { user } = useAuth();
  const name = user?.name?.trim() || user?.email || "";
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word[0])
    .join("")
    .toUpperCase();
  const menu = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const wide = matchMedia("(min-width:1081px)");
    const onResize = () => {
      if (wide.matches) menu.current?.close();
    };
    wide.addEventListener("change", onResize);
    return () => wide.removeEventListener("change", onResize);
  }, []);
  return (
    <div
      className={s.shell}
      data-dev={process.env.NODE_ENV === "development"}
      onPointerMove={(event) => {
        if (event.pointerType === "touch" || !(event.target instanceof Element)) return;
        const card = event.target.closest<HTMLElement>(".modelCard, .four .feature");
        if (!card || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const rect = card.getBoundingClientRect();
        card.style.setProperty("--x", event.clientX - rect.left + "px");
        card.style.setProperty("--y", event.clientY - rect.top + "px");
      }}
      onPointerDownCapture={(event) => {
        if (event.button === 0 && event.isPrimary && event.target instanceof Element)
          waterPop(event.clientX, event.clientY, event.target);
      }}
      onKeyDownCapture={(event) => {
        if (event.repeat || !(event.target instanceof Element)) return;
        if (event.key !== "Enter" && event.key !== " ") return;
        const control = event.target.closest("button,a");
        if (!control || (event.key === " " && control.tagName === "A")) return;
        const box = control.getBoundingClientRect();
        waterPop(box.left + box.width / 2, box.top + box.height / 2, control);
      }}
    >
      <div className={s.atmosphere} aria-hidden />
      <Sidebar />
      <dialog
        className={s.drawer}
        ref={menu}
        aria-label="Navigation"
        onClick={(e) => {
          if (e.target === e.currentTarget) menu.current?.close();
        }}
      >
        <Sidebar close={() => menu.current?.close()} />
      </dialog>
      <main>
        <header>
          <button
            className={s.mobile}
            aria-label="Open navigation"
            onClick={() => menu.current?.showModal()}
          >
            <Menu size={21} />
          </button>
          <h1>{title}</h1>
          <HistorySearch />
          {refresh && (
            <button className={s.refresh} disabled={loading} aria-label="Refresh" onClick={refresh}>
              <RefreshCw size={16} />
              <span>Refresh</span>
            </button>
          )}
          <div className={s.user} title={name}>
            <div aria-hidden>{initials}</div>
            <span>{name}</span>
          </div>
        </header>
        <article className={path === "/dashboard" ? s.dashboard : "studio"} aria-busy={loading}>
          {children}
        </article>
      </main>
    </div>
  );
}
