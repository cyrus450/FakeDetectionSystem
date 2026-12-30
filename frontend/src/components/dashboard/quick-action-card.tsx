"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { PointerEvent } from "react";
import Flow from "./flow";
import s from "./dashboard.module.css";

interface Props {
  name: "Image" | "Video" | "Audio" | "Text";
  formats: string;
  count?: number;
  href: string;
  preview: () => void;
  reset: () => void;
}

const art = {
  Image: { src: "/dashboard/photo.svg", style: s.photoMini },
  Video: { src: "/auth/cinema-small.webp", style: s.cinemaMini },
  Audio: { src: "", style: s.soundMini },
  Text: { src: "/auth/pages-small.webp", style: s.bookMini },
};

function highlight(event: PointerEvent<HTMLAnchorElement>) {
  if (event.pointerType === "touch" || matchMedia("(prefers-reduced-motion: reduce)").matches)
    return;
  const card = event.currentTarget;
  const box = card.getBoundingClientRect();
  const x = event.clientX - box.x,
    y = event.clientY - box.y;
  card.style.setProperty("--px", x + "px");
  card.style.setProperty("--py", y + "px");
  card.style.setProperty("--rx", (0.5 - y / box.height) * 3 + "deg");
  card.style.setProperty("--ry", (x / box.width - 0.5) * 3 + "deg");
}

export default function QuickActionCard({ name, formats, count, href, preview, reset }: Props) {
  const { src, style } = art[name];
  return (
    <Link
      href={href}
      data-media={name}
      onFocus={preview}
      onBlur={reset}
      onPointerEnter={preview}
      onPointerMove={highlight}
      onPointerLeave={reset}
      onPointerCancel={reset}
    >
      <div className={s.mini + " " + style}>
        {src ? (
          <Image src={src} alt="" loading="eager" unoptimized width={160} height={110} />
        ) : (
          <Flow variant="audio" />
        )}
      </div>
      <strong>
        {name}
        <span className="sr-only"> detection</span>
      </strong>
      {count !== undefined && (
        <span>
          {count} {count === 1 ? "analysis" : "analyses"}
        </span>
      )}
      <small>{formats}</small>
      <ArrowUpRight size={18} />
    </Link>
  );
}
