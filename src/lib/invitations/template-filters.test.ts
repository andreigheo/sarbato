import { expect, it } from "vitest";
import { invitationTemplates } from "./editor-model";
import { isScene, scenes } from "./scenes";
import { createTemplateSearch } from "./template-search";
import {
  changeFilter,
  emptyFilters,
  filterTemplates,
  readTemplateFilters,
  templateParams,
} from "./template-filters";
import {
  templateTags,
  subcategories,
  styleLabels,
  eventLabels,
  coverColors,
} from "./template-tags";

const search = createTemplateSearch(invitationTemplates);
function browse(query: string) {
  const filters = readTemplateFilters(new URLSearchParams(query));
  return filterTemplates(search(filters.query), filters);
}

it("classifies every cover in its existing event without unused or duplicate tags", () => {
  const all = browse("");
  expect(all.items).toEqual(invitationTemplates);
  expect(all.items).toHaveLength(500);
  for (const { id } of all.items) {
    const [sub, styles, colors] = templateTags[id];
    expect(subcategories[sub][0], id).toBe(
      isScene(id) ? scenes[id].event : "plain",
    );
    for (const tags of [styles, colors]) {
      expect(tags.length, id).toBeGreaterThan(0);
      expect(new Set(tags).size, id).toBe(tags.length);
    }
  }
  for (const [counts, labels] of [
    [all.events, eventLabels],
    [all.subs, subcategories],
    [all.styles, styleLabels],
    [all.colors, coverColors],
  ] as const)
    expect([...counts.keys()].sort()).toEqual(Object.keys(labels).sort());
});

it("counts alternative choices under the other filters, without changing search order", () => {
  const filters = readTemplateFilters(
    new URLSearchParams(
      "eveniment=wedding&subcategorie=gradina&stil=floral&culoare=rosu",
    ),
  );
  const results = filterTemplates(invitationTemplates, filters);
  expect(results.items.map((t) => t.id)).toContain("herbar");
  for (const [key, labels, counts] of [
    ["event", eventLabels, results.events],
    ["subcategory", subcategories, results.subs],
    ["style", styleLabels, results.styles],
    ["color", coverColors, results.colors],
  ] as const) {
    for (const id of Object.keys(labels)) {
      if (
        key === "subcategory" &&
        subcategories[id as keyof typeof subcategories][0] !== filters.event
      )
        continue;
      expect(counts.get(id) ?? 0, id).toBe(
        filterTemplates(invitationTemplates, changeFilter(filters, key, id))
          .items.length,
      );
    }
  }
  expect(
    browse("q=prilejuri&stil=romantic&culoare=roz").items.map((t) => t.id),
  ).toEqual(["promisiuni", "bratara"]);
  expect(browse("q=prilejuri&eveniment=festival").items).toHaveLength(0);
});
it("round-trips shareable filters and discards stale or unknown options", () => {
  const selected = changeFilter(emptyFilters, "subcategory", "cer");
  expect(selected.event).toBe("baptism");
  const next = changeFilter(selected, "event", "birthday");
  expect(next.subcategory).toBe("");
  expect(
    readTemplateFilters(
      new URLSearchParams(
        "eveniment=birthday&subcategorie=cer&stil=constructor&culoare=invalid",
      ),
    ),
  ).toEqual(next);
  const combined = {
    ...selected,
    style: "poveste",
    color: "turcoaz",
    query: "Până la lună",
  } as const;
  expect(readTemplateFilters(templateParams(combined))).toEqual(combined);
  expect(
    browse(templateParams(combined).toString()).items.map((t) => t.id),
  ).toEqual(["luna"]);
});
