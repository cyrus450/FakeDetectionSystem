"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import type { Player } from "@/components/auth/particles";
import Flow from "./flow";
import s from "./dashboard.module.css";

const textures = ["portrait", "cinema", "pages"];
const modes = ["portrait", "film", "sound", "book"] as const;

export default function BannerArt({ mode }: { mode: number }) {
  const area = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const player = useRef<Player | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const abort = new AbortController();
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const fallback = () => {
      if (abort.signal.aborted) return;
      abort.abort();
      setReady(false);
      player.current = null;
    };
    async function load() {
      const compact =
        window.innerWidth < 900 ||
        !matchMedia("(pointer:fine)").matches ||
        navigator.hardwareConcurrency <= 4;
      const size = compact ? 8192 : 16384;
      const engine = import("@/components/auth/particles");
      const [images, samples] = await Promise.all([
        Promise.all(
          textures.map(async (name) => {
            const image = new window.Image();
            image.src = "/auth/" + name + "-small.webp";
            await image.decode();
            return image;
          }),
        ),
        engine.then(async ({ sampleStride }) => {
          // Each power-of-two prefix covers all four objects. If the host
          // ignores Range, the typed view still limits the GPU allocation.
          const bytes = size * sampleStride;
          const response = await fetch(
            compact ? "/auth/formations-small.bin" : "/auth/formations.bin",
            {
              signal: abort.signal,
              headers: compact ? undefined : { Range: `bytes=0-${bytes - 1}` },
            },
          );
          if (!response.ok) throw new Error("Particle data unavailable");
          const data = await response.arrayBuffer();
          if (data.byteLength < bytes) throw new Error("Incomplete particle data");
          return new Uint8Array(data, 0, bytes);
        }),
      ]);
      const { createPlayer } = await engine;
      if (abort.signal.aborted) return;
      const instance = createPlayer({
        canvas: canvas.current!,
        artwork: area.current!,
        images,
        samples,
        embedded: true,
        paused: motion.matches,
        onFailure: fallback,
      });
      if (abort.signal.aborted) return;
      player.current = instance;
      setReady(true);
    }
    const preference = () => player.current?.pause(motion.matches);
    motion.addEventListener("change", preference);
    void load().catch(fallback);
    return () => {
      abort.abort();
      motion.removeEventListener("change", preference);
      player.current?.dispose();
      player.current = null;
    };
  }, []);
  useEffect(() => {
    if (ready) player.current?.select(mode);
  }, [ready, mode]);
  return (
    <div
      ref={area}
      className={s.art}
      aria-hidden="true"
      data-mode={modes[mode]}
      data-renderer={ready ? "webgl" : "still"}
    >
      {!ready &&
        (mode === 2 ? (
          <Flow variant="audio" />
        ) : (
          <Image
            src={"/auth/" + textures[mode === 3 ? 2 : mode] + "-small.webp"}
            alt=""
            loading="eager"
            width={768}
            height={512}
            unoptimized
          />
        ))}
      <canvas className={s.surface} ref={canvas} />
      <span className={s.beam} />
    </div>
  );
}
