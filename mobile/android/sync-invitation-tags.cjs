// Run from the repository root with the same tsx require hook as sync-invitations.cjs.
const fs = require("node:fs");
const {templateTags, subcategories, styleLabels, coverColors} = require("../../src/lib/invitations/template-tags.ts");
const root = __dirname + "/src/main/assets";
const catalog = JSON.parse(fs.readFileSync(root + "/catalog.json"));
const tags = Object.fromEntries(catalog.map(({id}) => {
  const [category, styles, colors] = templateTags[id];
  if (!subcategories[category] || !styles.every(key => styleLabels[key]) || !colors.every(key => coverColors[key])) {
    throw Error("Invalid classification " + id);
  }
  return [id, {category, styles, colors}];
}));
if (Object.keys(tags).length !== catalog.length) throw Error("Duplicate template");
fs.writeFileSync(root + "/catalog-tags.json", JSON.stringify({tags, subcategories, styleLabels, coverColors}));
console.log(Object.keys(tags).length, Object.keys(styleLabels).length, Object.keys(coverColors).length);
