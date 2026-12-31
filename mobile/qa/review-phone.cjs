// Display original frames at equal widths. No crop, stretching or masking.
// Usage: node review-phone.cjs M094 previous.png current.png comparison.png [--reference-size]
const path = require('node:path');
const fs = require('node:fs/promises');
const sharp = require('sharp');

async function main() {
  const [frame, previous, current, output, profile] = process.argv.slice(2);
  if (!/^M\d{3}$/.test(frame) || !output?.endsWith('.png')) throw Error('Cadru sau ieșire nevalidă.');
  const concept = path.resolve(__dirname, '../../docs/mobile/referinte', frame + '.png');
  const original = profile === '--reference-size';
  if (profile && !original) throw Error('Profil necunoscut.');
  const target = original ? await sharp(concept).metadata() : {width:1224, height:2700};
  const width = original ? target.width : 410, gap = 12, bar = 54;
  const labels = ['Concept ' + frame, 'Înainte', 'Acum'];
  const paths = [concept, previous, current];
  const layers = [];
  let height = 0;
  for (const [i, file] of paths.entries()) {
    const source = sharp(file);
    const meta = await source.metadata();
    if (i && (meta.width !== target.width || meta.height !== target.height))
      throw Error(`Profilul trebuie să fie ${target.width} × ${target.height}.`);
    const { data, info } = await (original ? source : source.resize({width})).png().toBuffer({resolveWithObject:true});
    const left = i * (width + gap);
    height = Math.max(height, info.height);
    const label = Buffer.from(`<svg width="${width}" height="${bar}">
      <text x="${width / 2}" y="34" text-anchor="middle" fill="#481138" font-family="DejaVu Sans" font-size="19" font-weight="bold">${labels[i]}</text>
    </svg>`);
    layers.push({input:label, left, top:0}, {input:data, left, top:bar});
  }
  await fs.mkdir(path.dirname(output), {recursive:true});
  await sharp({create:{width:3*width+2*gap,height:height+bar,channels:3,background:'#e7e2e5'}})
    .composite(layers).png().toFile(output);
}
main().catch(e=>{process.stderr.write(e.message+'\n');process.exitCode=1;});
