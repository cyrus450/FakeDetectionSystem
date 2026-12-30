"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { BookOpen, Film, Image as Picture, Mic } from "lucide-react";
import type { Player } from "./particles";
import styles from "./auth.module.css";

const modules = [
  {
    label: "Image",
    icon: Picture,
    title: "See beyond",
    accent: "appearances.",
    description: "Analyze images for signs of digital manipulation.",
  },
  {
    label: "Video",
    icon: Film,
    title: "Uncover",
    accent: "every frame.",
    description: "Explore video content for signs of manipulation.",
  },
  {
    label: "Audio",
    icon: Mic,
    title: "Hear what's",
    accent: "authentic.",
    description: "Analyze audio for signs of synthetic generation.",
  },
  {
    label: "Text",
    icon: BookOpen,
    title: "Read between",
    accent: "the lines.",
    description: "Identify patterns of AI-generated text.",
  },
];

const art = ["portrait", "cinema", "pages"];

function Still({ index }: { index: number }) {
  if (index === 2) {
    return (
      <svg className={styles.face} viewBox="0 0 600 400" aria-hidden="true" fill="none">
        <defs>
          <linearGradient id="spectrum">
            <stop stopColor="#ab75ff" />
            <stop offset=".54" stopColor="#398bff" />
            <stop offset="1" stopColor="#22f3ff" />
          </linearGradient>
        </defs>
        {Array.from({ length: 48 }, (_, i) => (
          <path
            key={i}
            stroke="url(#spectrum)"
            opacity=".65"
            d={`M0 200 C 150 ${160 + 3 * i} 120 ${450 - i * 7} 240 ${112 + i * 3} S 360 ${426 - i * 6} 443 ${153 + i} S 545 192 600 200`}
          />
        ))}
      </svg>
    );
  }
  const path = "/auth/" + art[index === 3 ? 2 : index];
  return (
    <picture>
      <source media="(max-width:899px)" srcSet={path + "-small.webp"} />
      <Image
        src={path + ".webp"}
        alt=""
        width={1536}
        height={1024}
        loading="eager"
        unoptimized
        className={styles.face}
      />
    </picture>
  );
}

export default function Hologram() {
  const artwork = useRef<HTMLButtonElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const player = useRef<Player | null>(null);
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [state, setState] = useState<"loading" | "ready" | "fallback">("loading");

  useEffect(() => {
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const abort = new AbortController();
    const view = canvas.current!;

    const area = artwork.current!;
    function preferMotion() {
      setPaused(motion.matches);
      player.current?.pause(motion.matches);
    }
    function fallback() {
      if (abort.signal.aborted) return;
      player.current = null;
      setState("fallback");
    }
    async function load() {
      const suffix = window.innerWidth < 900 ? "-small" : "";
      const [code, samples, images] = await Promise.all([
        import("./particles"),
        fetch("/auth/formations" + suffix + ".bin", { signal: abort.signal }).then(
          async (response) => {
            if (!response.ok) throw new Error("Particle samples unavailable");
            return new Uint8Array(await response.arrayBuffer());
          },
        ),
        Promise.all(
          art.map(async (name) => {
            const image = new window.Image();
            image.src = "/auth/" + name + suffix + ".webp";
            await image.decode();
            return image;
          }),
        ),
      ]);
      if (abort.signal.aborted) return;
      if (samples.length !== (suffix ? 8192 : 65536) * code.sampleStride)
        throw new Error("Incomplete point data");
      setPaused(motion.matches);
      setState("ready");
      player.current = code.createPlayer({
        canvas: view,
        images,
        artwork: area,
        samples,
        paused: motion.matches,
        onModule: setActive,
        onFailure: fallback,
      });
    }
    motion.addEventListener("change", preferMotion);
    // Wait for layout before allocating GPU resources.
    const observer = new ResizeObserver(() => {
      if (!view.clientWidth || abort.signal.aborted) return;
      observer.disconnect();
      void load().catch(fallback);
    });
    observer.observe(view);
    return () => {
      observer.disconnect();
      abort.abort();
      motion.removeEventListener("change", preferMotion);
      player.current?.dispose();
      player.current = null;
    };
  }, []);

  const entry = modules[active];
  const ready = state === "ready";
  return (
    <div
      className={styles.showcase}
      data-scene={state}
      data-module={entry.label}
      data-paused={paused}
    >
      <button
        ref={artwork}
        type="button"
        className={styles.hologram}
        aria-label={`Pulse ${entry.label.toLowerCase()} particles`}
        disabled={!ready || paused}
      >
        {!ready && <Still index={active} />}
        <canvas ref={canvas} aria-hidden="true" className={styles.particles} />
        <span className={styles.beam} />
        <span className={styles.ring} />
      </button>
      <div className={styles.intro} key={active}>
        <p>
          {entry.title} <span>{entry.accent}</span>
        </p>
        <p>{entry.description}</p>
      </div>
      <div className={styles.controls} role="group" aria-label="Detection animations">
        {modules.map(({ label, icon: Icon }, i) => (
          <button
            key={label}
            type="button"
            disabled={state === "loading"}
            aria-pressed={i === active}
            onClick={() => (ready ? player.current?.select(i) : setActive(i))}
          >
            <Icon size={22} strokeWidth={1.6} aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
      {ready && (
        <button
          type="button"
          className={styles.motion}
          aria-pressed={paused}
          onClick={() => {
            player.current?.pause(!paused);
            setPaused(!paused);
          }}
        >
          Reduce motion
        </button>
      )}
    </div>
  );
}
