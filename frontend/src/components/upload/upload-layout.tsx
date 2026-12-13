"use client";

import { ReactNode } from "react";

import AppShell from "@/components/layout/app-shell";

interface UploadLayoutProps {
  title: string;
  description: string;
  children: ReactNode;
}

export default function UploadLayout({
  title,
  description,
  children,
}: UploadLayoutProps) {
  return (
    <AppShell>

      <div className="mx-auto w-full max-w-7xl space-y-6 sm:space-y-8">

        {/* Page Header */}

        <section>

          <h1 className="text-3xl font-black tracking-tight text-white sm:text-4xl xl:text-5xl">
            {title}
          </h1>

          <p className="mt-4 max-w-3xl text-lg leading-8 text-zinc-400">
            {description}
          </p>

        </section>

        {/* Content */}

        <section className="rounded-3xl border border-white/10 bg-zinc-900/40 p-4 backdrop-blur-xl sm:p-8">

          {children}

        </section>

      </div>

    </AppShell>
  );
}
