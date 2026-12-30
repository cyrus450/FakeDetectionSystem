// From frontend: node src/components/auth/pack-points.mjs
// Each record has three 12-bit UV pairs with RGB and one procedural UV pair.
import { writeFile } from "node:fs/promises";
import sharp from "sharp";

const count = 65536;
const points = Buffer.alloc(count * 21);
let seed = 618;
const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;

function spread(v) {
  v = (v | (v << 4)) & 0x0f0f;
  v = (v | (v << 2)) & 0x3333;
  return (v | (v << 1)) & 0x5555;
}

function sample(u, v, pixel, y = v) {
  return { u, v, pixel, key: spread(Math.floor(u * 256)) | (spread(Math.floor(y * 256)) << 1) };
}

async function surface(name) {
  const {
    data,
    info: { width, height },
  } = await sharp("public/auth/" + name + ".webp")
    .removeAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });
  // Stratified importance sampling captures fine filaments without filling shadows.
  const cdf = new Float64Array(width * height);
  let total = 0;
  for (let p = 0; p < cdf.length; p++) {
    const exposure = Math.max(data[p * 3], data[p * 3 + 1], data[p * 3 + 2]);
    total += Math.max(0, exposure - 36);
    cdf[p] = total;
  }
  if (!total) throw new Error("Empty surface " + name);
  const samples = [];
  for (let i = 0, p = 0; i < count; i++) {
    const threshold = ((i + random()) / count) * total;
    while (cdf[p] <= threshold) p++;
    samples.push(
      sample(((p % width) + random()) / width, (Math.floor(p / width) + random()) / height, p * 3),
    );
  }
  return { data, samples };
}

function wave() {
  // Three separate ribbons. Match particles along x and approximately by altitude.
  return {
    samples: Array.from({ length: count }, (_, i) => {
      const u = ((i % 512) + 0.5) / 512;
      const v = ((i >> 9) + 0.5) / 128;
      return sample(u, v, null, 0.5 - 0.34 * Math.sin(14 * u + v * 5.6) + (v - 0.5) * 0.29);
    }),
  };
}

for (const [i, name] of ["portrait", "cinema", "pages", "wave"].entries()) {
  const { samples, data } = name === "wave" ? wave() : await surface(name);
  // Morton ordering keeps neighbours together. Bit reversal makes every
  // power-of-two draw range a representative subset, including on phones.
  samples.sort((a, b) => a.key - b.key);
  samples.forEach(({ u, v, pixel }, rank) => {
    let j = rank;
    j = ((j & 0x5555) << 1) | ((j >> 1) & 0x5555);
    j = ((j & 0x3333) << 2) | ((j >> 2) & 0x3333);
    j = ((j & 0x0f0f) << 4) | ((j >> 4) & 0x0f0f);
    j = ((j & 255) << 8) | (j >> 8);
    const offset = j * 21 + i * 6;
    points.writeUIntLE(Math.round(u * 4095) | (Math.round(v * 4095) << 12), offset, 3);
    if (data) data.copy(points, offset + 3, pixel, pixel + 3);
  });
}
await writeFile("public/auth/formations.bin", points);
await writeFile("public/auth/formations-small.bin", points.subarray(0, 8192 * 21));
