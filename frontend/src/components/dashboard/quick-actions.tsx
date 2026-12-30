"use client";

import QuickActionCard from "./quick-action-card";
import type { DashboardData } from "@/types/dashboard";
import s from "./dashboard.module.css";

// Keep format hints aligned with the pickers in the individual workspaces.
const media = [
  { name: "Image", field: "image_count", href: "/upload/image", formats: "JPG · PNG · WebP" },
  { name: "Video", field: "video_count", href: "/upload/video", formats: "MP4 · MOV · AVI" },
  { name: "Audio", field: "audio_count", href: "/upload/audio", formats: "MP3 · WAV" },
  { name: "Text", field: "text_count", href: "/upload/text", formats: "TXT · PDF · DOCX" },
] as const;

export default function QuickActions({
  stats,
  select,
}: {
  stats?: DashboardData;
  select?: (index: number) => void;
}) {
  return (
    <>
      <div className={s.sectionTitle}>
        <h3 id="quick-heading">{stats ? "Quick detection" : "Analysis workspaces"}</h3>
      </div>
      <section className={s.quick} aria-labelledby="quick-heading">
        {media.map(({ field, ...card }, i) => (
          <QuickActionCard
            key={field}
            {...card}
            count={stats?.[field]}
            preview={() => select?.(i)}
            reset={() => select?.(0)}
          />
        ))}
      </section>
    </>
  );
}
