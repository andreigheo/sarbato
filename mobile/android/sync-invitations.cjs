// From the root: node -r ./apps/worker/node_modules/tsx/dist/cjs/index.cjs mobile/android/sync-invitations.cjs
// Pass --art-only to refresh the illustrated pages without touching the catalogue.
// Only export public design metadata and local preview artwork, never starter identities.
const fs = require("node:fs");
const { invitationTemplates } = require("../../src/lib/invitations/editor-model.ts");
const { scenes } = require("../../src/lib/invitations/scenes.ts");
const { artDirection } = require("../../src/lib/invitations/atelier.ts");
const sharp = require(require.resolve("sharp", {paths:[require.resolve("next")]}));
const artOnly = process.argv.includes("--art-only");
const root = __dirname + "/src/main/assets";
fs.mkdirSync(root + "/catalog", {recursive: true});
const models = invitationTemplates.map(({id,name,description,design}) => {
  if (!/^[a-z0-9_-]+$/i.test(id)) throw Error(id);
  const png = "public/invitation-art/" + (id === "nocturne" ? "nocturne-glass.webp" : id + "-preview.webp");
  const art = fs.existsSync(png);
  if (art && !artOnly) fs.copyFileSync(png, root + "/catalog/" + id + ".webp");
  return {id,name,description,design,event:scenes[id]?.event ?? "all",art};
});
if (new Set(models.map(m=>m.id)).size !== models.length) throw Error("Duplicate model ID");
if (!artOnly) fs.writeFileSync(root + "/catalog.json", JSON.stringify(models));

async function illustratedPages() {
  sharp.concurrency(1);
  sharp.cache(false);
  const dir = root + "/stationery";
  fs.mkdirSync(dir, {recursive:true});
  const covers = root + "/catalog-covers";
  fs.mkdirSync(covers, {recursive:true});
  for (const id of ["bujor", "amalfi", "livada", "perla"]) {
    fs.copyFileSync("public/invitation-art/" + id + "-1.webp", covers + "/" + id + ".webp");
  }
  const css = fs.readFileSync("src/components/invitations/scene.module.css", "utf8");
  const headers = new Map(Array.from(css.matchAll(/\.canvas\[data-scene="([\w-]+)"\] \.card\s*\{[^}]*?--header:\s*(\d+)cqw/g),
    m => [m[1], Number(m[2])]));
  const index = {};
  const catalogue = new Set(JSON.parse(fs.readFileSync(root + "/catalog.json")).map(m => m.id));
  let bytes = 0;
  for (const {id,art,design} of models) {
    if (!catalogue.has(id)) throw Error("Catalogue missing " + id);
    if (!art || id === "nocturne") continue; // nocturne-glass is already a single illustration
    const {portrait,focus,borderSpace} = artDirection(id);
    index[id] = {portrait,focus,header:portrait === "frame" ? headers.get(id) ?? 65 : borderSpace,
      surface:design.surface,text:design.text,accent:design.accent};
    // Cover, temporary reveal, and full-size paper. Keep the complete edges of each original.
    for (const [frame,width,quality] of [[0,184,52],[1,128,42],[2,384,57]]) {
      const file = id + "-" + frame + ".webp";
      const info = await sharp("public/invitation-art/" + file)
        .resize({width,withoutEnlargement:true}).webp({quality,effort:3}).toFile(dir + "/" + file);
      bytes += info.size;
    }
  }
  fs.writeFileSync(dir + "/index.json", JSON.stringify(index));
  console.log(models.length, "models,", Object.keys(index).length, "illustrated scenes,", bytes, "bytes");
}
illustratedPages().catch(error => { console.error(error); process.exitCode = 1; });
