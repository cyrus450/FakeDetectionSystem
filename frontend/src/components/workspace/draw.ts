const TAU = Math.PI * 2,
  { sin, cos, PI, pow } = Math;
// A deterministic star field keeps the scene stable across frames and resizes.
let seed = 57091;
const rand = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
const stars = Array.from({ length: 520 }, () => [rand(), rand(), rand(), rand()]);
const pal = ["#b05bff", "#885efe", "#4884ff", "#328bff", "#1ed6ff", "#5ff9fc"];

export type SceneKind = "scan" | "book" | "pipeline" | "model";
export function drawScene(
  c: CanvasRenderingContext2D,
  tm: number,
  frames: Record<string, HTMLImageElement>,
  kind: SceneKind,
  index: number,
  w: number,
  h: number,
  bend: number,
  lift: number,
  flash: number,
) {
  switch (kind) {
    case "scan":
      return stage(w, h, index);
    case "book":
      return book(w, h);
    case "pipeline":
      return pipeline(w, h, index);
    case "model":
      return thumb(w, h, index);
  }

  function path(points: number[][], color: string | CanvasGradient, width = 0.8, alpha = 1) {
    c.strokeStyle = color;
    c.lineWidth = width;
    c.globalAlpha = alpha;
    c.beginPath();
    for (const [x, y] of points) c.lineTo(x, y);
    c.stroke();
  }
  function dot(x: number, y: number, r = 1, color = "#91eaff", alpha = 0.9) {
    c.fillStyle = color;
    c.globalAlpha = alpha;
    c.beginPath();
    c.arc(x, y, r, 0, TAU);
    c.fill();
  }
  function fog(x: number, y: number, w: number, h: number, col: string, alpha = 0.3) {
    c.save();
    c.translate(x, y);
    c.scale(w, h);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, col);
    g.addColorStop(0.42, col + "64");
    g.addColorStop(1, col + "00");
    c.fillStyle = g;
    c.globalAlpha = alpha;
    c.fillRect(-1, -1, 2, 2);
    c.restore();
  }
  function ring(
    x: number,
    y: number,
    w: number,
    h: number,
    col: string | CanvasGradient,
    alpha = 0.5,
    start = 0,
    end = TAU,
    line = 0.8,
  ) {
    c.beginPath();
    c.ellipse(x, y, w, h, 0, start, end);
    c.strokeStyle = col;
    c.lineWidth = line;
    c.globalAlpha = alpha;
    c.stroke();
  }
  function image(key: string, x: number, y: number, w: number, h: number, alpha = 1) {
    if (frames[key]?.naturalWidth) {
      c.globalAlpha = alpha;
      c.drawImage(frames[key], x, y, w, h);
    }
  }
  function grad(x: number, r: number, cols = pal) {
    const g = c.createLinearGradient(x, 0, x + r, 0);
    cols.forEach((col, i) => g.addColorStop(i / (cols.length - 1), col));
    return g;
  }
  function sparkles(w: number, h: number, num = 135) {
    for (let i = 0; i < num; i++) {
      const [a, b, d, e] = stars[i];
      const x = w * a,
        y = h * b + 3 * sin(i + tm * 0.46);
      const k = e * (0.54 + 0.38 * sin(i + tm * 1.7));
      dot(x, y, d * 0.97 + 0.15, a > 0.46 ? "#63e6ff" : "#ac90ff", k);
      if (d > 0.946) fog(x, y, 6, 5, pal[i % 6], k * 0.55);
    }
  }
  function beam(x: number, y: number, w: number, k: number) {
    fog(x, y, w * 0.52, 20, "#04d8ff", 0.32 * k);
    fog(x, y, w * 0.44, 4, "#00faff", 0.87 * k);
    path(
      [
        [x - w / 2, y],
        [x + w / 2, y],
      ],
      grad(x - w / 2, w, ["#00eaff00", "#3beaff", "#e1ffff", "#27e2ff", "#00fbff00"]),
      1.35,
      k,
    );
  }
  function corner(x: number, y: number, w: number, h: number, z = 18, opacity = 0.92) {
    for (const X of [-1, 1])
      for (const Y of [-1, 1]) {
        c.save();
        c.translate(x + (X * w) / 2, y + (Y * h) / 2);
        c.scale(-X, -Y);
        c.strokeStyle = X < 0 ? "#aaa1ff" : "#5af7ff";
        c.lineWidth = 1.8;
        c.lineCap = "round";
        c.globalAlpha = opacity;
        c.beginPath();
        c.moveTo(z, 0);
        c.lineTo(6, 0);
        c.arcTo(0, 0, 0, 6, 6);
        c.lineTo(0, z);
        c.stroke();
        c.restore();
      }
  }
  function face(x: number, y: number, h: number, mini = false) {
    const w = h;
    const up = h * (0.42 + 0.21 * sin(tm * 0.93 - 1.38));
    image("hologram", x - w / 2, y - h / 2, w, h, 1);
    const cx = x - 1,
      cy = y - h / 2 + up;
    if (!mini) {
      c.save();
      c.translate(x - h / 2, y - h / 2);
      c.scale(h / 480, h / 480);
      const pts = [
        [160, 167],
        [211, 117],
        [266, 161],
        [305, 184],
        [349, 172],
        [393, 166],
        [383, 224],
        [287, 239],
        [220, 214],
        [354, 253],
        [297, 284],
        [369, 299],
        [369, 372],
        [276, 340],
      ];
      for (const [j, k] of [
        [0, 1],
        [0, 2],
        [0, 8],
        [1, 2],
        [1, 4],
        [2, 3],
        [2, 8],
        [2, 4],
        [3, 4],
        [4, 5],
        [5, 6],
        [6, 9],
        [4, 6],
        [3, 9],
        [3, 7],
        [7, 8],
        [7, 10],
        [7, 9],
        [9, 11],
        [10, 11],
        [10, 13],
        [11, 12],
        [12, 13],
      ])
        path([pts[j], pts[k]], "#73eaff", 1, 0.29);
      pts.forEach(([u, v], i) => {
        const a = 0.5 + 0.45 * sin(tm * 2 + i);
        fog(u, v, 10, 10, "#1ae5ff", a * 0.65);
        dot(u, v, 2.45, "#c0f9ff", a + 0.2);
      });
      c.restore();
    }
    beam(cx, cy, w * 1.22, 0.9);
  }
  // Render in a common 330-unit space so all three modes fit the scanner.
  function stage(w: number, h: number, mode: number) {
    const mobile = innerWidth <= 700,
      ratio = Math.min(h / 330, w / (mobile ? 466 : 918));
    const cx = mobile ? w * 0.5 : w * (innerWidth < 900 ? 0.777 : 0.735),
      cy = h * 0.5;
    c.save();
    c.translate(cx, cy);
    c.scale(ratio, ratio);
    c.globalCompositeOperation = "lighter";
    fog(34, -5, 314, 179, "#0a65d5", 0.22);
    fog(-92, 35, 244, 166, "#5e09cd", 0.21);
    c.save();
    c.translate(-340, -167);
    sparkles(644, 345, 265);
    c.restore();
    const ink = grad(-401, 665, ["#7149ff00", "#a352ff", "#5063ff", "#17eaff", "#718aff00"]);
    for (let j = 0; j < 2; j++)
      for (let n = 0; n < 21; n++) {
        const f = [];
        for (let i = 0; i < 124; i++) {
          const k = i / 123,
            x = -416 + k * 684;
          const y =
            23 +
            j * 34 +
            sin(9.3 * k + j * 3.45 + tm * 0.35) * 36 +
            (n - 10) * 2.36 * cos(k * 7 + tm * 0.21) +
            13 * sin(16 * k + j) -
            53 * k;
          f.push([x, y]);
        }
        path(f, ink, n === 5 ? 1.28 : 0.72, n === 5 ? 0.55 : 0.14);
      }
    for (let k = 0; k < 185; k++) {
      const [a, b, r, v] = stars[k];
      const u = (a + tm * 0.037) % 1,
        x = -388 + 646 * u,
        y =
          (v > 0.42 ? 23 : 57) +
          sin(9.3 * u + (v > 0.42 ? 0 : 3.45) + tm * 0.35) * 36 +
          (b - 0.5) * 68 +
          13 * sin(16 * u + (v > 0.42 ? 0 : 1)) -
          53 * u;
      dot(x, y, 1.22 * r + 0.1, x < 0 ? "#bb6dff" : "#6deeff", 0.64 * u + 0.09);
    }
    c.translate(bend * 22, lift * 19);
    for (let n = 0; n < 4; n++) {
      const rx = 75 + n * 21,
        ry = rx * 0.128;
      ring(0, 136, rx, ry, ink, 0.35, 0, TAU, 0.7);
      const a = tm * 0.42 + n * PI * 0.6;
      ring(0, 136, rx, ry, n % 2 ? "#47e8ff" : "#9464ff", 0.86, a, a + 1.7, 1.25);
    }
    fog(0, 135, 125, 16, "#12aaff", 0.46);
    if (mode === 0) {
      const y = sin(tm * 0.76) * 2 - 6;
      corner(0, -6, 287, 247, 21);
      face(0, y, 315);
      for (const s of [-1, 1]) {
        for (let i = -10; i < 11; i++) {
          const y = -5 + i * 8;
          path(
            [
              [s * 149, y],
              [s * (i % 5 === 0 ? 158 : 153), y],
            ],
            "#a5cffe",
            0.75,
            i % 5 === 0 ? 0.55 : 0.27,
          );
        }
      }
    } else if (mode === 1) {
      c.save();
      c.translate(0, -10);
      for (let l = 0; l < 3; l++) {
        const rot = tm * 0.23,
          g = grad(-150, 300);
        const project = (i: number, j: number) => [
          (i - 0.5) * 217 + (j - 0.5) * 124,
          (j - 0.5) * 83 -
            (i - 0.5) * 50 +
            66 -
            l * (51 + sin(tm) * 4) -
            l *
              41 *
              Math.exp(-((i - 0.57) ** 2 + (j - 0.61) ** 2) * 18) *
              (1 + 0.085 * cos((i + j) * 57 + rot)),
        ];
        for (let i = 0; i <= 30; i++)
          for (let k = 0; k < 2; k++) {
            const pts = [];
            for (let j = 0; j <= 60; j++)
              pts.push(k ? project(i / 30, j / 60) : project(j / 60, i / 30));
            path(pts, g, i % 30 === 0 ? 1.6 : 0.64, 0.29 + l * 0.15);
          }
      }
      c.restore();
    } else if (mode === 2) {
      c.save();
      c.translate(0, -8);
      c.rotate(tm * 0.14);
      for (let i = 0; i < 30; i++)
        ring(0, 0, 76 + i * 2, 76 + i * 2, pal[i % 6], 0.14 + 0.72 * Number(i % 9 === 0), i, i + 5);
      for (let i = 0; i < 92; i++) {
        const n = (TAU * i) / 92;
        path(
          [
            [104 * cos(n), 104 * sin(n)],
            [(i % 4 ? 109 : 116) * cos(n), (i % 4 ? 109 : 116) * sin(n)],
          ],
          "#67ceff",
          1.35,
          0.72,
        );
      }
      for (let i = 0; i < 10; i++) {
        c.rotate(TAU / 10);
        for (let j = 0; j < 28; j++) {
          const a = j / 27;
          path(
            [
              [48 * cos(a * 0.6), 48 * sin(a * 0.6)],
              [85 * cos(a * 0.55 + 1.0), 85 * sin(a * 0.55 + 1)],
            ],
            pal[i % 6],
            0.85,
            0.64,
          );
        }
      }
      fog(0, 0, 64, 64, "#4c55ff", 0.6);
      fog(0, 0, 29, 29, "#00faff", 0.9);
      fog(0, 0, 11, 11, "#a6ffff", 0.99);
      c.restore();
    }
    if (flash > 0)
      fog(0, 0, 170, 165, "#59c8ff", Math.max(0, 0.19 - (performance.now() - flash) * 0.00066));
    c.restore();
  }
  function book(w: number, h: number) {
    c.save();
    c.globalCompositeOperation = "lighter";
    const scale = Math.min(w / 383, h / 191);
    c.translate(w / 2, h / 2);
    c.scale(scale, scale);
    fog(0, 29, 162, 72, "#087cdc", 0.21);
    fog(-96, 23, 94, 100, "#6411db", 0.16);
    c.save();
    c.translate(-196, -100);
    sparkles(392, 196, 140);
    c.restore();
    const g = grad(-199, 398, ["#be4dff00", "#be4dff", "#2b8aff", "#3fe3ff", "#43edff00"]);
    for (let n = 0; n < 16; n++) {
      const f = [];
      for (let i = 0; i < 112; i++) {
        const x = -200 + (400 * i) / 111;
        f.push([
          x,
          50 + 19 * cos(x * 0.024 + tm * 0.38) + (n - 8) * 1.85 * sin(x * 0.028 + tm * 0.15),
        ]);
      }
      path(f, g, 0.65, 0.21);
    }
    const k = sin(tm * 0.95) * 2;
    image("pages", -104, -45 + k, 208, 139);
    for (let i = 0; i < 46; i++) {
      const [a, , y, r] = stars[i];
      const v = (a + tm * 0.09) % 1,
        x = (y - 0.5) * 211 * pow(v, 0.64),
        s = 50 - 130 * v;
      dot(x, s, 0.43 + r, i % 2 ? "#b999ff" : "#49e0ff", sin(v * PI) * 0.85);
    }
    const labels: [string, number, number, number][] = [
      ["syntax", -109, -35, 15],
      ["voice", -20, -68, 20],
      ["tone", 100, -53, 14],
      ["context", 3, -24, 17],
      ["rhythm", 132, 5, 12],
      ["style", -146, 14, 13],
      ["A", -148, -65, 10],
      ["?", 55, -45, 14],
      ["¶", -54, -51, 12],
      ["Aa", 151, -28, 10],
    ];
    labels.forEach(([word, x, y, size], i) => {
      c.save();
      c.translate(x + sin(i + tm * 0.55) * 4, y + cos(i * 3 + tm * 0.66) * 6);
      c.rotate(sin(i + tm * 0.42) * 0.077);
      c.font = `${i === 1 ? 500 : 420} ${size}px Geist,system-ui`;
      c.fillStyle = i % 3 === 0 ? "#b797ff" : i % 3 === 1 ? "#5deeff" : "#71adff";
      c.globalAlpha = i > 5 ? 0.6 : 0.92;
      c.textAlign = "center";
      c.shadowColor = c.fillStyle;
      c.shadowBlur = 11;
      c.fillText(word, 0, 0);
      c.restore();
    });
    c.restore();
  }
  function squares(x: number, y: number, size: number, num: number, shade = 0, tilt = 0.3) {
    const P = (j: number, k: number) => [
      x + (j - 0.5) * size * (1 - tilt),
      y + (k - 0.5) * size + (j - 0.5) * size * tilt,
    ];
    for (let j = 0; j < num; j++)
      for (let k = 0; k < num; k++) {
        const i = j / num,
          l = k / num,
          b = 0.95 / num,
          z = stars[(j * num + k + 51 * shade) % 501],
          glow = 0.5 + 0.5 * sin(tm * 1.8 - z[0] * 24 + j / 3);
        const points = [P(i, l), P(i + b, l), P(i + b, l + b), P(i, l + b), P(i, l)];
        const color = pal[Math.min(5, Math.floor(2.7 * i + z[2] * 2 + shade * 0.5))];
        c.fillStyle = color;
        path(points, color, 0.5, 0.34);
        c.globalAlpha = 0.04 + 0.39 * glow * glow + 0.15 * z[1];
        c.fill();
      }
    path([P(0, 0), P(1, 0), P(1, 1), P(0, 1), P(0, 0)], grad(x - size * 0.5, size), 1.05, 0.9);
  }
  function network(x: number, y: number, w: number, h: number, count: number[]) {
    const col = count.map((n, i) =>
      Array.from({ length: n }, (_, j) => [
        x + w * (i / (count.length - 1) - 0.5),
        y + ((j - (n - 1) / 2) * h) / Math.max(...count) + sin(tm * 0.7 + i + j) * 1.7,
      ]),
    );
    for (let k = 1; k < col.length; k++)
      for (const [i, a] of col[k - 1].entries())
        for (const [j, b] of col[k].entries()) {
          const color = pal[Math.floor((k * 5) / col.length)];
          path([a, b], color, 0.76, 0.22 + 0.11 * sin(tm + i + j));
          if (!((i * 3 + j + k) % 5)) {
            const q = (tm * 0.64 + j * 0.28 + i / 7) % 1;
            dot(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, 1.25, "#88faff", 0.86);
          }
        }
    col.forEach((layer, i) =>
      layer.forEach(([x, y], j) => {
        const col = pal[Math.min(5, Math.floor((6 * i) / count.length))];
        fog(x, y, 13, 13, col, 0.32);
        dot(x, y, 3.14 + sin(tm * 2 + i + j) * 0.52, col);
        dot(x - 0.23, y - 0.2, 1.14, "#b6faff", 0.87);
      }),
    );
  }
  function vector(x: number, y: number, w: number, h: number, mode: number) {
    for (let i = 0; i < 380; i++) {
      const [a, b, e, m] = stars[i],
        t = tm * 0.28 + (mode === 2 ? i / 45 : a * TAU);
      const k = mode === 2 ? i / 380 - 0.5 : a - 0.5,
        j = k * w;
      const n = mode === 2 ? k * 10.8 + tm + PI * (i % 2) : k * 4.8 + tm + ((i % 3) * TAU) / 3;
      const v = h * 0.32 * (sin(n) + 0.36 * (e - 0.5)) + cos(n) * 7 * m;
      dot(x + j + cos(t) * 4, y + v, 1.25 * b + 0.46, pal[Math.floor(a * 5.98)], 0.39 + m * 0.6);
    }
  }
  function tokens(x: number, y: number, multi = false, kind = 0) {
    const groups = kind === 7 ? ["ing", "rea", "ion", "tio"] : ["the", "blue", "ribbon", "away"];
    groups.forEach((word, i) => {
      const dx = x + (multi ? ((i % 2) - 0.5) * 68 : (i - 1.5) * 63),
        dy =
          y + (multi ? Math.floor(i / 2) * 47 - 22 : 8 * sin(tm * 0.7 + i * 1.9)) + sin(tm + i) * 2;
      c.beginPath();
      c.roundRect(dx - 27, dy - 14, 54, 28, 7);
      const color = pal[i + 1];
      c.lineWidth = 0.9;
      c.strokeStyle = color;
      c.globalAlpha = 0.76;
      c.stroke();
      c.fillStyle = color;
      c.globalAlpha = 0.16;
      c.fill();
      c.fillStyle = "#bddeff";
      c.globalAlpha = 1;
      c.font = "13px Geist,system-ui";
      c.textAlign = "center";
      c.fillText(word, dx, dy + 4.3);
    });
  }
  function pipeline(w: number, h: number, id: number) {
    c.save();
    c.globalCompositeOperation = "lighter";
    const s = Math.min(w / 620, h / 241);
    c.translate(w / 2, h * 0.465);
    c.scale(s, s);
    c.translate(-310, 0);
    const colors = grad(0, 620);
    fog(133, 0, 147, 116, "#363cf9", 0.19);
    fog(337, 0, 111, 92, "#066dea", 0.19);
    fog(506, 0, 102, 91, "#091ade", 0.22);
    c.save();
    c.translate(4, -117);
    sparkles(610, 224, 241);
    c.restore();
    for (let i = 0; i < 2; i++) {
      for (let j = 0; j < 19; j++) {
        const pts = [],
          x0 = i ? 357 : 169,
          ex = i ? 433 : 267;
        for (let k = 0; k < 50; k++) {
          const t = k / 49,
            x = x0 + (ex - x0) * t,
            y = (j - 9) * (3.8 + 1.43 * cos(6.28 * t)) + 11 * sin(4 * t + j * 0.28 + tm * 0.4);
          pts.push([x, y]);
        }
        path(pts, colors, 0.68, 0.35);
        if (j % 2) {
          const [x, y] = pts[Math.floor(((tm * 0.6 + j * 0.26) % 1) * 49)];
          fog(x, y, 6, 3, "#43eaff", 0.4);
          dot(x, y, 1.1, "#b2faff", 0.88);
        }
      }
    }
    c.save();
    c.translate(bend * 11, lift * 11);
    if (id === 2) {
      face(110, 0, 165);
      corner(110, -2, 145, 138, 14, 0.73);
    } else if (id === 0) {
      squares(112, 0, 113, 11, 0, -0.12);
      beam(115, 39 * sin(tm), 142, 1);
    } else if (id === 1) {
      mountain(110, 5, 153, 134);
      corner(111, 0, 144, 110, 11);
    } else if (id < 0) squares(110, 0, 96, 7);
    else tokens(104, 1, true, id);
    c.restore();
    if ([4, 8].includes(id)) vector(313, 0, 145, 159, 1);
    else if (id === 6 || id === 9) bars(315, 0, 120, 151);
    else
      for (let k = 0; k < 3; k++)
        squares(
          274 + k * 36 + cos(tm * 0.6 + k) * 3,
          (-1 + k) * 10 + sin(tm * 0.9 + k) * 3,
          103,
          9,
          k,
          0.47,
        );
    if ([1, 2, 6, 7, 8, 9].includes(id)) linear();
    else network(500, 0, 142, 177, [4, 7, 6, 3, 1]);
    if (flash)
      fog(316, 0, 213, 141, "#43b9ed", Math.max(0, 0.29 - (performance.now() - flash) * 0.0008));
    c.restore();
  }
  function bars(x: number, y: number, w: number, h: number) {
    for (let i = 0; i < 13; i++) {
      const v = (0.46 + 0.25 * sin(i * 2.4 + tm) + 0.22 * cos(i * 0.73)) * h;
      c.fillStyle = pal[Math.floor(i / 2.21)];
      c.globalAlpha = 0.84;
      c.beginPath();
      c.roundRect(x - w / 2 + (w * i) / 13, y - v / 2, w / 20, v, 4);
      c.fill();
    }
  }
  function mountain(x: number, y: number, w: number, h: number) {
    const g = grad(x - w / 2, w);
    for (let i = 0; i < 26; i++) {
      const f = [];
      for (let k = 0; k <= 63; k++) {
        const t = k / 63,
          s = i / 25,
          n = t - 0.45 - 0.15 * sin(s * 5 + tm * 0.31),
          v = Math.exp(-11 * n * n) * (1 + 0.14 * sin(t * 48 + s * 7) + 0.18 * cos(s * 11 + t * 8));
        f.push([x + w * (t - 0.5), y + h * (0.22 + 0.28 * (s - 0.5) - v * 0.46)]);
      }
      path(f, g, 0.67, 0.62);
    }
  }
  function thumb(w: number, h: number, id: number) {
    c.save();
    c.globalCompositeOperation = "lighter";
    const r = Math.min(h / 100, w / 275);
    c.translate(w / 2, h * 0.46);
    c.scale(r, r);
    fog(0, 0, 119, 52, id < 3 ? "#004ed7" : "#660bff", 0.18);
    if (id === 0) mountain(0, 0, 196, 87);
    if (id === 1)
      for (let i = 0; i < 4; i++)
        squares(-42 + 28 * i, (-1.5 + i) * 1.2 + 4 * sin(tm + i), 51, 6, i, 0.38);
    if (id === 2) {
      face(0, 0, 94, true);
      corner(0, -1, 96, 70, 9, 0.76);
    }
    if (id === 3 || id === 7) {
      c.scale(0.76, 0.8);
      tokens(0, 1, false, id);
    }
    if (id === 4 || id === 8) vector(0, 0, 191, 70, id === 8 ? 2 : 1);
    if (id === 5 || id === 9 || id < 0)
      network(0, 0, 153, 81, id === 5 ? [3, 5, 6, 5, 3] : [5, 4, 2, 1]);
    if (id === 6) bars(0, 0, 156, 79);
    c.restore();
  }
  function linear() {
    // One weighted connection per illustrated feature into a single output.
    const cy = 0;
    for (let i = 0; i < 11; i++) {
      const y = (i - 5) * 14,
        x = 434 + 6 * cos(i * 1.1 + tm * 0.23);
      const hue = pal[i % 5],
        J = (q: number, s: number) => [
          x + q * (128 - (x - 434)),
          y * (1 - (3 - 2 * q) * q * q) + q * (1 - q) * sin(tm * 0.55 + i) * s * 32,
        ];
      for (let z = 0; z < 4; z++) {
        const f = Array.from({ length: 45 }, (_, j) => J(j / 44, 0.6 + z * 0.57));
        path(f, grad(430, 130, ["#ba84ff", "#608dff", "#4bfcff"]), z ? 0.64 : 1.1, z ? 0.21 : 0.59);
      }
      const [u, v] = J((tm * 0.53 + stars[i][2]) % 1, 0.88);
      dot(x, y, 2.9, hue);
      dot(x, y, 1.18, "#e4eaff", 0.86);
      fog(x, y, 14, 11, hue, 0.63);
      fog(u, v, 7, 6, "#7bcfff", 0.61);
      dot(u, v, 1.43, "#91f6ff", 0.93);
    }
    fog(562, cy, 52, 45, "#094aff", 0.39);
    fog(562, cy, 24, 21, "#21ccff", 0.52);
    for (let i = 0; i < 4; i++) {
      const a = tm * (i % 2 ? 1 : -1) * 0.67 + i * 1.67;
      ring(
        562,
        cy,
        12 + 5 * i,
        12 + 5 * i,
        i % 2 ? "#85b9fc" : "#5bf9ff",
        i % 2 ? 0.47 : 0.86,
        a,
        a + 5 - i * 0.38,
        i === 0 ? 1.47 : 0.87,
      );
    }
    dot(562, cy, 5 + sin(tm * 2.8) * 0.57, "#00e5ff");
    dot(562, cy, 2, "#c3faff");
  }
}
