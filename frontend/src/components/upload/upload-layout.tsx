"use client";

import { ReactNode } from "react";

import AppShell from "@/components/layout/app-shell";

interface UploadLayoutProps {
  title: string;
  description: string;
  children: ReactNode;
}

export default function UploadLayout({ title, description, children }: UploadLayoutProps) {
  return (
    <AppShell>
      <section aria-label={title}>
        <p className="sr-only">{description}</p>
        {children}
      </section>
    </AppShell>
  );
}
