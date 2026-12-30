"use client";

import { useEffect, useRef } from "react";

type Variant = "banner" | "side" | "audio";

// A deterministic field keeps the specks in place when the panel is resized.
function starsForPanel() {
  let seed = 57091;
  const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  return Array.from({ length: 370 }, () => [rand(), rand(), rand(), rand()]);
}
const stars = starsForPanel();

function draw(ctx: CanvasRenderingContext2D, w: number, h: number, variant: Variant, time: number) {
  ctx.clearRect(0, 0, w, h);
  const side = variant === "side",
    hero = variant === "banner",
    audio = variant === "audio";
  const grad = ctx.createLinearGradient(0, 0, w, h * 0.15);
  const palette = audio
    ? ["#d24aec", "#6532ff", "#175cff", "#05d8ff", "#1fbdff"]
    : ["#5255fc", "#8a58ff", "#bc62ff", "#1878f8", "#29f8ff"];
  palette.forEach((color, i) => grad.addColorStop(i / 4, color));
  ctx.globalCompositeOperation = "lighter";
  ctx.fillStyle = grad;
  function coord(u: number, layer: number, n: number) {
    if (audio) {
      const x = u - 0.5,
        env = 0.05 + 0.34 * Math.exp(-11 * x * x);
      return (
        h *
        (0.51 +
          (Math.sin(x * (19 + 3 * layer) + n * 1.66 + 2.25 * layer - time * 1.63) +
            0.28 * n +
            0.24 * Math.sin(33 * x + time * 0.73)) *
            env *
            (1 - 0.22 * layer))
      );
    }
    if (side)
      return (
        h *
        (0.5 +
          (layer - 1) * 0.053 +
          0.13 * Math.sin(u * 3.7 + layer * 1.08 - time * 0.21) +
          n * 0.035 * Math.cos(u * 5 + layer * 1.1) +
          0.175 * (u - 0.5))
      );
    return (
      h *
      (0.54 +
        (layer - 1) * 0.081 +
        0.147 * Math.sin(u * 12 + layer * 0.75 - time * 0.31) +
        0.113 * Math.cos(u * 8.8 + layer * 0.97 - time * 0.16) +
        n * 0.048 * Math.cos(u * 17 + layer + time * 0.31))
    );
  }
  const count = audio ? 25 : 16;
  for (let layer = 0; layer < 3; layer++) {
    for (let i = 0; i < count; i++) {
      const n = i / (count - 1) - 0.5;
      ctx.beginPath();
      for (let j = 0; j <= 145; j++) {
        const u = j / 145;
        ctx.lineTo(u * w, coord(u, layer, n));
      }
      ctx.strokeStyle = grad;
      ctx.globalAlpha = audio ? 0.26 : side ? 0.215 : 0.2;
      ctx.lineWidth = 0.64;
      ctx.stroke();
      if (i === 0 || i === count - 1 || i === 7) {
        ctx.lineWidth = audio ? 1 : 0.95;
        ctx.globalAlpha = audio ? 0.58 : side ? 0.34 : 0.43;
        ctx.stroke();
        ctx.globalAlpha = audio ? 0.02 : 0.055;
        ctx.lineWidth = 5;
        ctx.stroke();
      }
    }
  }
  for (const [u, v, size, s] of stars) {
    if (audio && size < 0.71) continue;
    const x = u * w;
    const y =
      size < 0.53 && !audio
        ? v * h
        : coord(u, Math.floor(s * 3), (v - 0.5) * 2.3) +
          h * (v - 0.5) * 0.22 +
          3 * Math.sin(time * 0.37 + s * 28);
    ctx.globalAlpha = (audio ? 0.7 : 0.5) * (0.59 + 0.38 * Math.sin(s * 47 + time * 1.39));
    ctx.fillStyle = s < 0.45 ? "#aeceff" : grad;
    ctx.beginPath();
    ctx.arc(x, y, size * size * (audio ? 1 : 1.28) + 0.18, 0, 2 * Math.PI);
    ctx.fill();
  }
  if (hero) {
    ctx.strokeStyle = grad;
    const alpha = [0.23, 0.18, 0.21];
    for (let j = 0; j < 3; j++) {
      ctx.beginPath();
      for (let n = 0; n <= 180; n++) {
        const u = n / 180,
          s = coord(u, j, 0.54);
        ctx.lineTo(u * w, s + 11 * Math.sin(23 * u + time * 0.81 + j));
      }
      ctx.globalAlpha = alpha[j];
      ctx.lineWidth = 0.75;
      ctx.stroke();
      ctx.globalAlpha = 0.04;
      ctx.lineWidth = 7;
      ctx.stroke();
      for (let k = 0; k < 83; k++) {
        const r = stars[k + j * 90],
          u = (r[0] + time * 0.02) % 1;
        const y = coord(u, j, 0.54) + 11 * Math.sin(23 * u + time * 0.81 + j) + 17 * (r[1] - 0.5);
        ctx.globalAlpha = 0.29 + 0.39 * r[2];
        ctx.fillStyle = r[2] > 0.6 ? "#caeaff" : grad;
        ctx.beginPath();
        ctx.arc(u * w, y, 0.25 + 0.84 * r[3] * r[3], 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "destination-in";
  const mask = ctx.createLinearGradient(0, 0, w, 0);
  if (hero) {
    mask.addColorStop(0, "#0000");
    mask.addColorStop(0.36, "#0000");
    mask.addColorStop(0.5, "#0006");
    mask.addColorStop(0.66, "#000f");
    mask.addColorStop(0.81, "#0006");
    mask.addColorStop(0.92, "#0000");
  } else if (side) {
    mask.addColorStop(0, "#000");
    mask.addColorStop(0.77, "#000b");
    mask.addColorStop(1, "#0002");
  } else {
    mask.addColorStop(0, "#0000");
    mask.addColorStop(0.15, "#000");
    mask.addColorStop(0.83, "#000");
    mask.addColorStop(1, "#0000");
  }
  ctx.fillStyle = mask;
  ctx.fillRect(0, 0, w, h);
}

export default function Flow({ variant }: { variant: Variant }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let w = 0,
      h = 0,
      visible = false,
      frame = 0,
      last = -Infinity;
    function tick(now: number) {
      if (now - last >= 40) {
        const time = motion.matches ? 1 : now / 1000;
        draw(ctx!, w, h, variant, variant === "audio" ? time * 0.48 + 1.6 : time);
        last = now;
      }
      if (!motion.matches) frame = requestAnimationFrame(tick);
    }
    function schedule() {
      cancelAnimationFrame(frame);
      if (!visible || document.hidden || !w || !h) return;
      last = -Infinity;
      tick(performance.now());
    }
    const resize = new ResizeObserver(() => {
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      const scale = Math.min(devicePixelRatio, w < 560 ? 1.5 : 2);
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      schedule();
    });
    const view = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      schedule();
    });
    resize.observe(canvas);
    view.observe(canvas);
    motion.addEventListener("change", schedule);
    document.addEventListener("visibilitychange", schedule);
    return () => {
      cancelAnimationFrame(frame);
      view.disconnect();
      resize.disconnect();
      motion.removeEventListener("change", schedule);
      document.removeEventListener("visibilitychange", schedule);
    };
  }, [variant]);
  return <canvas ref={ref} aria-hidden="true" />;
}
