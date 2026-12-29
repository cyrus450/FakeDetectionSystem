"use client";

import { useEffect, useRef } from "react";
import { drawScene, type SceneKind } from "./draw";

// Each illustration owns its clock and stops drawing outside the viewport.
export default function Scene({
  kind,
  index = 0,
  className,
}: {
  kind: SceneKind;
  index?: number;
  className?: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const parent = canvas?.parentElement;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !parent || !ctx) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const frames: Record<string, HTMLImageElement> = {};
    let frame = 0,
      visible = false,
      last = 0,
      width = 0,
      height = 0,
      x = 0,
      y = 0,
      pan = 0,
      tilt = 0;
    const started = performance.now();
    function request() {
      if (!document.hidden && !frame) frame = requestAnimationFrame(render);
    }
    const render = (now: number) => {
      frame = 0;
      if (document.hidden || !width || !height) return;
      if (visible && !reduced.matches) request();
      if (visible && !reduced.matches && last && now - last < (kind === "model" ? 48 : 32)) return;
      last = now;
      pan += (x - pan) * 0.13;
      tilt += (y - tilt) * 0.13;
      ctx.clearRect(0, 0, width, height);
      ctx.save();
      drawScene(
        ctx,
        reduced.matches ? 1.25 : Math.max(0, now - started) / 1000,
        frames,
        kind,
        index,
        width,
        height,
        reduced.matches ? 0 : pan,
        reduced.matches ? 0 : tilt,
        reduced.matches ? 0 : started,
      );
      ctx.restore();
    };
    const move = (event: PointerEvent) => {
      if (event.pointerType === "touch" || reduced.matches) return;
      const rect = parent.getBoundingClientRect();
      x = (event.clientX - rect.left) / rect.width - 0.5;
      y = (event.clientY - rect.top) / rect.height - 0.5;
    };
    function reset() {
      x = y = 0;
    }
    const size = new ResizeObserver(([entry]) => {
      width = entry.contentRect.width;
      height = entry.contentRect.height;
      const ratio = Math.min(devicePixelRatio, kind === "model" ? 1.5 : 2);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      last = 0;
      request();
    });
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) request();
    });
    if (kind === "book" || (kind === "scan" ? index === 0 : index === 2)) {
      const key = kind === "book" ? "pages" : "hologram";
      const image = new Image();
      frames[key] = image;
      image.onload = request;
      image.src = "/auth/" + key + ".webp";
    }
    observer.observe(canvas);
    size.observe(canvas);
    parent.addEventListener("pointermove", move);
    parent.addEventListener("pointerleave", reset);
    reduced.addEventListener("change", request);
    document.addEventListener("visibilitychange", request);
    return () => {
      visible = false;
      observer.disconnect();
      size.disconnect();
      cancelAnimationFrame(frame);
      Object.values(frames).forEach((image) => (image.onload = null));
      parent.removeEventListener("pointermove", move);
      parent.removeEventListener("pointerleave", reset);
      reduced.removeEventListener("change", request);
      document.removeEventListener("visibilitychange", request);
    };
  }, [kind, index]);
  return <canvas ref={ref} className={className} data-scene={kind} aria-hidden />;
}
