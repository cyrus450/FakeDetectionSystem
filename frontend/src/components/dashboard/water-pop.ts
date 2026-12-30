const bursts = new Set<HTMLCanvasElement>();
export function waterPop(x: number, y: number, el: Element) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || el.closest(":disabled")) return;
  const ink = getComputedStyle(el).getPropertyValue("--rgb").trim() || "47,223,255";
  const c = document.createElement("canvas");
  c.width = c.height = 192;
  c.style.cssText = `position:fixed;width:96px;height:96px;inset:${y - 48}px auto auto ${x - 48}px;z-index:9999;pointer-events:none;mix-blend-mode:screen`;
  c.setAttribute("aria-hidden", "true");
  const g = c.getContext("2d");
  if (!g) return;
  g.scale(2, 2);
  g.translate(48, 48);
  const colors = [ink, "73,193,255", ink, "163,123,255"];
  const drops = Array.from(
    { length: 9 },
    (_, i) =>
      [
        (Math.PI * 2 * (i + Math.random() * 0.7)) / 9,
        18 + Math.random() * 20,
        1.35 + Math.random() * 1.05,
        colors[i % 4],
      ] as const,
  );
  const start = performance.now();
  if (bursts.size >= 5) clearPops();
  bursts.add(c);
  (el.closest("dialog") || document.body).append(c);
  const paint = (n: number) => {
    const t = Math.max(0, (n - start) / 285);
    if (t >= 1 || !bursts.has(c) || document.hidden) {
      c.remove();
      bursts.delete(c);
      return;
    }
    g.clearRect(-48, -48, 96, 96);
    for (const [a, d, s, color] of drops) {
      const r = 3 + d * (1 - (1 - t) ** 2.3);
      g.save();
      g.translate(Math.cos(a) * r, Math.sin(a) * r - 9 * t + 13 * t * t);
      g.rotate(a);
      g.fillStyle = `rgb(${color})`;
      g.shadowColor = g.fillStyle;
      g.shadowBlur = 6;
      g.globalAlpha = 1 - t * t;
      g.beginPath();
      g.ellipse(0, 0, s * (1.85 - 1.7 * t), s * (1 - 0.78 * t), 0, 0, Math.PI * 2);
      g.fill();
      g.restore();
    }
    requestAnimationFrame(paint);
  };
  paint(start);
}
export function clearPops() {
  for (const canvas of bursts) canvas.remove();
  bursts.clear();
}
