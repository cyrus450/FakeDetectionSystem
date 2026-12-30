import { BufferAttribute, BufferGeometry, CanvasTexture, PlaneGeometry } from "three";

export const sampleStride = 21;
const clamp = (x: number) => Math.max(0, Math.min(1, x));
const bell = (x: number, y: number) => Math.exp(-x * x - y * y);

// Camera-aligned relief in a 3 x 2 unit frustum. Use the same depth function
// for the sampled vertices and mesh so they stay registered while rotating.
function depth(mode: number, u: number, v: number) {
  if (mode === 0) {
    const skull = Math.sqrt(clamp(1 - ((u - 0.66) / 0.35) ** 2 - ((v - 0.41) / 0.58) ** 2));
    const cheek = bell((u - 0.7) / 0.13, (v - 0.48) / 0.1);
    const socket = bell((u - 0.73) / 0.085, (v - 0.33) / 0.05);
    const nose = bell((u - 0.91) / 0.058, (v - 0.48) / 0.1);
    const jaw = bell((u - 0.84) / 0.12, (v - 0.79) / 0.14);
    return 0.56 * skull + 0.11 * cheek - 0.1 * socket + 0.36 * nose + 0.24 * jaw - 0.15;
  }
  if (mode === 1) {
    const across = u - 0.52 + (v - 0.47) * 0.13;
    const foreground = clamp((v - 0.06 + 0.1 * Math.sin(u * 6)) * 14) * clamp((0.91 - u) * 14);
    return -0.49 + foreground * (0.63 + 0.44 * Math.cos(5.8 * across)) - 0.26 * v;
  }
  const fold = Math.abs(u - 0.66 + (0.78 - v) * 0.27);
  return (v - 0.47) * 0.95 + 0.21 * Math.sin(9 * fold) + 0.17 * Math.cos(5 * v + 1);
}

export function buildSurface(mode: number, compact: boolean) {
  // The sound ribbons use separate strips to avoid bridges across frequencies.
  const columns = mode === 2 ? (compact ? 180 : 360) : compact ? 76 : 150;
  const rows = mode === 2 ? (compact ? 14 : 28) : compact ? 52 : 100;
  const plane = new PlaneGeometry(1, 1, columns, rows);
  const position = plane.attributes.position;
  for (let i = 0; i < position.count; i++) {
    const u = plane.attributes.uv.getX(i);
    const v = 1 - plane.attributes.uv.getY(i);
    position.setXYZ(i, u, v, mode === 2 ? 0 : depth(mode, u, v));
  }
  return plane;
}

export function buildGeometry(samples: Uint8Array) {
  const geometry = new BufferGeometry();
  const count = samples.length / sampleStride;
  const targets = ["position", "film", "book", "audio"];
  for (const [slot, name] of targets.entries()) {
    const coords = new Float32Array(count * 3);
    const colors = new Uint8Array(count * 3);
    for (let i = 0; i < count; i++) {
      const k = i * sampleStride + slot * 6;
      const u = (samples[k] + ((samples[k + 1] & 15) << 8)) / 4095;
      const v = ((samples[k + 1] >> 4) + 16 * samples[k + 2]) / 4095;
      coords[3 * i] = u;
      coords[3 * i + 1] = v;
      if (name === "audio") continue;
      coords[3 * i + 2] = depth(slot === 2 ? 3 : slot, u, v);
      colors[3 * i] = samples[k + 3];
      colors[3 * i + 1] = samples[k + 4];
      colors[3 * i + 2] = samples[k + 5];
    }
    geometry.setAttribute(name, new BufferAttribute(coords, 3));
    if (name !== "audio")
      geometry.setAttribute(name + "Tint", new BufferAttribute(colors, 3, true));
  }
  return geometry;
}

// A single atlas and draw call for the floating type, with no external fonts.
export function buildLetters() {
  const atlas = document.createElement("canvas");
  atlas.width = 512;
  atlas.height = 256;
  const ctx = atlas.getContext("2d")!;
  ctx.font = "100px Georgia, serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "white";
  [..."AaΩBxyR∑"].forEach((letter, i) =>
    ctx.fillText(letter, 64 + (i % 4) * 128, 68 + (i >> 2) * 128),
  );
  const texture = new CanvasTexture(atlas);
  texture.flipY = false;
  const geometry = new BufferGeometry();
  geometry.setAttribute(
    "position",
    new BufferAttribute(
      new Float32Array([
        0.23, 0.29, 0.23, 0.35, 0.18, 0.14, 0.43, 0.32, 0.18, 0.49, 0.2, 0.24, 0.55, 0.28, 0.18,
        0.58, 0.12, 0.12, 0.65, 0.18, 0.22, 0.74, 0.31, 0.19,
      ]),
      3,
    ),
  );
  return { texture, geometry };
}
