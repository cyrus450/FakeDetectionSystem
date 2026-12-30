"use client";

import Link from "next/link";
import { History, Upload } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import BannerArt from "./banner-art";
import Flow from "./flow";
import s from "./dashboard.module.css";

export default function WelcomeBanner({ mode }: { mode: number }) {
  const { user } = useAuth();
  const firstName = user?.name?.trim().split(/\s+/)[0];
  return (
    <section className={s.hero}>
      <Flow variant="banner" />
      <BannerArt mode={mode} />
      <div className={s.intro}>
        <h2>
          Welcome back
          {firstName ? (
            <>
              , <em>{firstName}.</em>
            </>
          ) : (
            "."
          )}
        </h2>
        <p>Check images, video, audio and text for signs of AI generation.</p>
        <div className={s.actions}>
          <Link href="/upload">
            <Upload size={17} />
            Upload
          </Link>
          <Link href="/history">
            <History size={17} />
            History
          </Link>
        </div>
      </div>
    </section>
  );
}
