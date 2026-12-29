import { expect, it } from "vitest";
import { invitationTemplates } from "./editor-model";
import { createTemplateSearch } from "./template-search";

const search = createTemplateSearch(invitationTemplates);
const ids = (query: string) => search(query).map(({ id }) => id);

it("indexes all 500 templates and preserves their order without a query", () => {
  expect(new Set(ids("")).size).toBe(500);
  expect(ids(" ... ")).toEqual(invitationTemplates.map((t) => t.id));
  expect(ids("prilejuri")).toHaveLength(30);
  expect(ids("orizonturi")).toHaveLength(120);
  for (const t of invitationTemplates)
    expect(ids(t.name)[0], t.name).toBe(t.id);
});
it.each([
  ["cerere Snagov", ["intrebare"]],
  ["reuniune cluj napoca", ["alumni"]],
  ["18ani", ["arcade", "majorat"]],
  ["70 de ani", ["saptezeci"]],
  ["nuntă de aur", ["aur", "jubileu"]],
  ["nunta de argint", ["argint", "timp", "kintsugi"]],
  ["1 an de căsătorie", ["hartiean"]],
  ["20 ani casatorie", ["portelan20"]],
  ["banchet clasa 8", ["optclase"]],
  ["banchet clasa a VIII-a", ["optclase"]],
  ["petrecere-surpriza", ["secret"]],
  ["cerere nasi botez", ["nasibotez"]],
  ["gemeni botez", ["doistele"]],
  ["bar mitzvah", ["mitzvah"]],
  ["SAVE the DATE", ["timbre"]],
  ["ong plantare", ["puiet"]],
  ["ferma oi", ["cas"]],
] as const)("resolves %s by occasion", (query, expected) => {
  expect(ids(query).sort()).toEqual([...expected].sort());
});
