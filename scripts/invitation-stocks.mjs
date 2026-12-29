// Original, seamless height fields for the invitation papers. Run from the
// repository root. The checked-in WebP tiles are neutral so custom inks work.
import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
const require = createRequire(import.meta.url);
const sharp = createRequire(require.resolve("next/package.json"))("sharp");
sharp.concurrency(1);
const dir = "public/invitation-art/stocks";
await mkdir(dir, { recursive: true });
const size = 256,
  tau = Math.PI * 2;
let seed = 731;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
const grid = Float32Array.from({ length: size * size }, () => random() * 2 - 1);
const wrap = (x, n) => ((x % n) + n) % n;
const sample = (x, y, n = size) => grid[wrap(y, n) * size + wrap(x, n)];
function noise(x, y, n) {
  const a = (x * n) / size,
    b = (y * n) / size,
    i = Math.floor(a),
    j = Math.floor(b);
  const u = (a - i) ** 2 * (3 - 2 * (a - i)),
    v = (b - j) ** 2 * (3 - 2 * (b - j));
  return (
    (1 - v) * ((1 - u) * sample(i, j, n) + u * sample(i + 1, j, n)) +
    v * ((1 - u) * sample(i, j + 1, n) + u * sample(i + 1, j + 1, n))
  );
}
const sin = (x, period) => Math.sin((x * tau) / period);
const line = (x, p, w) => (Math.abs(wrap(x + p / 2, p) - p / 2) < w ? 1 : 0);
const close = (x, w) => Math.max(0, 1 - Math.abs(x) / w);
const dent = (x, p) => 1 - Math.abs((2 * wrap(x, p)) / p - 1);
function cell(x, y, n) {
  const a = (x * n) / size,
    b = (y * n) / size;
  let first = 4,
    next = 4,
    value = 0;
  for (let i = Math.floor(a) - 1; i <= Math.floor(a) + 1; i++)
    for (let j = Math.floor(b) - 1; j <= Math.floor(b) + 1; j++) {
      const r = sample(i, j, n),
        s = sample(j, i + 4, n);
      const d = (a - i - 0.5 - 0.45 * r) ** 2 + (b - j - 0.5 - 0.45 * s) ** 2;
      if (d < first) {
        next = first;
        first = d;
        value = r;
      } else if (d < next) next = d;
    }
  return [Math.sqrt(next) - Math.sqrt(first), value];
}
const thread = (x, y, p) =>
  sin(x, p) * (1 + 0.7 * sin(y, p * 2)) + sin(y, p) * (1 - 0.7 * sin(x, p * 2));
function brocade(x, y) {
  const u = sin(x, 64),
    v = sin(y, 64);
  return (
    close(u * u + v * v - 0.73, 0.13) +
    0.6 * close(Math.abs(u * v) - 0.29, 0.06) +
    0.4 * close(Math.abs(u + v) - 0.26, 0.1)
  );
}
function lace(x, y) {
  const a = wrap(x + 32, 64) - 32,
    b = wrap(y + 32, 64) - 32;
  const r = Math.hypot(a, b),
    t = Math.atan2(a, b);
  return (
    close(r - 21 - 7 * Math.cos(t * 8), 1.6) +
    close(r - 9, 1.3) +
    close(r - 4, 2) +
    0.55 * close(r - 30, 1)
  );
}
function scales(x, y) {
  const arc = (a, b) =>
    close(wrap(b - 9 * dent(a + 24, 48) ** 2 + 16, 32) - 16, 1.45);
  return arc(x * 0.75, y) + arc(x * 0.75 + 24, y + 16);
}
const papers = {
  cotton: (x, y, m, f) => 23 * f + 17 * noise(x, y, 128) + 13 * m,
  laid: (x, y, m, f) => 10 * f + 20 * sin(y, 4) + 18 * line(x, 64, 1) + 7 * m,
  kraft: (x, y, m, f) => 31 * f + 16 * m + 14 * noise(x, y, 128),
  petal: (x, y, m, f) => 12 * f + 13 * m + 10 * noise(x, y, 64),
  linen: (x, y, m, f) =>
    19 * thread(x + m, y + m, 5.3333333333) +
    12 * f +
    12 * noise(x, 0, 64) +
    9 * noise(0, y, 64),
  silk: (x, y, m, f) =>
    4 * f +
    6 * sin(x - y, 4) +
    30 * sin(x + y * 0.5 + 7 * noise(x, y, 4), 128) +
    10 * m,
  velvet: (x, y, m, f) =>
    24 * f +
    19 * noise(x, y, 64) +
    18 * noise(x * 2, y, 4) +
    17 * noise(x, y, 8),
  brocade: (x, y, m, f) =>
    45 * brocade(x, y) + 11 * thread(x, y, 4) + 8 * f - 10,
  denim: (x, y, m, f) =>
    29 * sin(x + y, 8) + 15 * thread(x, y, 4) + 14 * f + 11 * noise(x, 0, 128),
  tweed: (x, y, m, f) =>
    27 * sin(32 * dent(x, 64) + y, 8) + 17 * thread(x, y, 4) + 17 * f + 9 * m,
  gingham: (x, y, m, f) =>
    38 * ((x % 64 < 32 ? 1 : -1) + (y % 64 < 32 ? 1 : -1)) +
    10 * thread(x, y, 4) +
    7 * f,
  leather: (x, y, m, f) => {
    const [edge, v] = cell(x + 1.6 * m, y + noise(x, y, 32), 21);
    return Math.min(1, edge * 8) * 47 + 16 * v + 9 * f - 34;
  },
  cork: (x, y, m, f) => {
    const [edge, v] = cell(x + 4 * m, y + noise(x, y, 32) * 6, 19);
    return v * 40 + 16 * m + 15 * f - 24 * close(edge, 0.11);
  },
  oak: (x, y, m, f) => {
    const a = x + 14 * noise(x, y, 4) + 2 * noise(x * 4, y, 8);
    return (
      24 * sin(a, 32) + 18 * sin(a * 3, 32) + 20 * noise(x * 6, y, 16) + 7 * f
    );
  },
  bamboo: (x, y, m, f) =>
    17 * noise(x * 4, y, 32) +
    25 * sin(x, 32) -
    38 * line(x, 32, 0.8) +
    18 * line(x + 1, 32, 0.6) +
    8 * f,
  marble: (x, y, m, f) => {
    const vein =
      noise(x, y, 4) +
      0.47 * noise(x, y, 8) +
      0.22 * m +
      0.1 * noise(x, y, 32) +
      0.06 * noise(x, y, 64);
    return (
      vein * 24 - 64 * close(vein, 0.09) + 24 * close(vein - 0.12, 0.06) + 5 * f
    );
  },
  pearl: (x, y, m, f) => {
    const t = sin(y + 21 * sin(x, 256) + 6 * m, 64);
    return 19 * t + 26 * t ** 9 + 16 * noise(x, y, 4) + 8 * f;
  },
  glass: (x, y, m, f) =>
    19 * f + 15 * noise(x, y, 128) + 9 * noise(x, y, 64) + 19 * sin(x + y, 128),
  slate: (x, y, m, f) =>
    24 * noise(x, y * 4, 8) +
    19 * noise(x, y * 4, 32) +
    22 * noise(x, y * 2, 4) +
    15 * f,
  metal: (x, y, m, f) =>
    26 * noise(x, y * 16, 8) +
    8 * f +
    28 * sin(x + y, 256) +
    8 * sin(x + y, 64),
  carbon: (x, y, m, f) => {
    const a = wrap(x + y, 32),
      b = wrap(x - y, 32);
    return a < 16 === b < 16
      ? 28 + 16 * sin(a, 16) + 7 * sin(b, 4)
      : -29 + 15 * sin(b, 16) + 10 * sin(a, 4) + 6 * f;
  },
  confetti: (x, y, m, f) => 8 * f + 7 * m,
  foil: (x, y, m, f) => {
    const [edge, v] = cell(x + 9 * m, y + 6 * noise(y, x, 16), 9);
    return v * 34 + 14 * m + 17 * f + 44 * close(edge, 0.08);
  },
  blueprint: (x, y, m, f) =>
    10 * f +
    24 * (line(x, 16, 0.65) + line(y, 16, 0.65)) +
    30 * (line(x, 64, 0.55) + line(y, 64, 0.55)) -
    6,
  terra: (x, y, m, f) =>
    27 * f + 22 * noise(x, y, 64) + 13 * m + 17 * noise(x, y, 8),
  canvas: (x, y, m, f) =>
    17 * f +
    15 * thread(x + noise(x, y, 64), y, 8) +
    16 * noise(x, y, 128) +
    10 * m,
  scales: (x, y, m, f) => 45 * scales(x, y) + 19 * sin(y, 32) + 11 * f,
  lace: (x, y, m, f) => 63 * lace(x, y) + 9 * thread(x, y, 4) + 8 * f - 15,
};
for (const [name, fn] of Object.entries(papers)) {
  const raster = new Float32Array(size * size);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++)
      raster[y * size + x] = fn(x, y, noise(x, y, 16), sample(x, y));
  const scatter = {
    petal: [92, 9, 3],
    kraft: [430, 13, 0.75],
    cotton: [800, 5, 0.65],
    confetti: [118, 5, 3],
    terra: [450, 1.7, 1.3],
    cork: [280, 2.7, 1.5],
    foil: [210, 1.2, 0.9],
    velvet: [2800, 2, 0.75],
  }[name];
  if (scatter) {
    const [count, length, width] = scatter;
    for (let n = 0; n < count; n++) {
      const x0 = (random() * size) | 0,
        y0 = (random() * size) | 0,
        angle = random() * tau,
        c = Math.cos(angle),
        s = Math.sin(angle),
        a = length * (0.45 + 0.65 * random()),
        b = width * (0.72 + 0.65 * random()),
        v = (random() < 0.58 ? -1 : 1) * (20 + 55 * random());
      for (let j = -length; j <= length; j++)
        for (let i = -length; i <= length; i++) {
          const u = (i * c + j * s) / a,
            w = (j * c - i * s) / b;
          const r =
            name === "confetti"
              ? Math.max(Math.abs(u), Math.abs(w))
              : u * u + w * w;
          if (r <= 1)
            raster[wrap(y0 + j, size) * size + wrap(x0 + i, size)] +=
              v * (1 - 0.46 * r);
        }
    }
  }
  const pixels = Buffer.alloc(size * size);
  for (let i = 0; i < raster.length; i++) {
    const prior = raster[wrap(i - size, size * size)],
      value = raster[i];
    const depth = [
      "lace",
      "brocade",
      "leather",
      "scales",
      "gingham",
      "laid",
    ].includes(name)
      ? 0.77
      : 0.22;
    pixels[i] = Math.round(
      Math.max(0, Math.min(255, 128 + value + (value - prior) * depth)),
    );
  }
  await sharp(pixels, { raw: { width: size, height: size, channels: 1 } })
    .webp({ quality: 79 })
    .toFile(dir + "/" + name + ".webp");
}
