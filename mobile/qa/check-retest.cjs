#!/usr/bin/env node
'use strict';

// Comparație numerică 1:1, fără verdict vizual. Coduri ca la diff: 0 identic, 1 diferit, 2 eroare.
const fs = require('node:fs');
const path = require('node:path');

function loadSharp() {
  let modulePath;
  try {
    modulePath = require.resolve('sharp');
  } catch {
    // Aceeași dependență locală ca în compare.sh, inclusiv instalarea pnpm neexpusă la rădăcină.
    const store = path.resolve(__dirname, '../../node_modules/.pnpm');
    const paths = fs.readdirSync(store).filter(name => name.startsWith('sharp@'))
      .sort().reverse().map(name => path.join(store, name));
    modulePath = require.resolve('sharp', { paths });
  }
  return require(modulePath);
}

function stats() {
  return { changed: 0, max: 0, bounds: null };
}

function record(group, x, y, delta) {
  group.changed++;
  group.max = Math.max(group.max, delta);
  const b = group.bounds ??= [x, y, x + 1, y + 1];
  b[0] = Math.min(b[0], x);
  b[1] = Math.min(b[1], y);
  b[2] = Math.max(b[2], x + 1);
  b[3] = y + 1; // Parcurgere pe rânduri, de sus în jos.
}

async function main(files) {
  if (files.length !== 2) throw Error('Utilizare: node check-retest.cjs precedent.png actual.png');
  const sharp = loadSharp();
  const read = file => sharp(file).toColourspace('srgb').ensureAlpha().raw()
    .toBuffer({ resolveWithObject: true });
  const { data: before, info: { width, height } } = await read(files[0]);
  const { data: after, info } = await read(files[1]);
  if (width !== info.width || height !== info.height) {
    throw Error(`Rezoluții diferite: ${width}×${height} și ${info.width}×${info.height}.`);
  }

  const full = stats();
  const channels = { R: stats(), G: stats(), B: stats(), A: stats() };
  const groups = Object.values(channels);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const offset = (y * width + x) * 4;
      let max = 0;
      for (let c = 0; c < 4; c++) {
        const delta = Math.abs(before[offset + c] - after[offset + c]);
        if (delta) record(groups[c], x, y, delta);
        max = Math.max(max, delta);
      }
      if (max) record(full, x, y, max);
    }
  }
  console.log(JSON.stringify({
    width, height, pixels: width * height, identical: full.changed === 0,
    boundsFormat: '[left, top, rightExclusive, bottomExclusive]', ...full, channels,
  }, null, 2));
  process.exitCode = full.changed ? 1 : 0;
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 2;
});
