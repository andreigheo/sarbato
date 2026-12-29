import type { InvitationDesign } from "./editor-model";
import {
  coverColors,
  eventLabels,
  styleLabels,
  subcategories,
  templateTags,
} from "./template-tags";

export type TemplateFilters = {
  query: string;
  event: keyof typeof eventLabels | "";
  subcategory: keyof typeof subcategories | "";
  style: keyof typeof styleLabels | "";
  color: keyof typeof coverColors | "";
};

export const emptyFilters: TemplateFilters = {
  query: "",
  event: "",
  subcategory: "",
  style: "",
  color: "",
};

function option<T extends object>(labels: T, value: string | null) {
  return value && Object.hasOwn(labels, value) ? (value as keyof T) : "";
}

export function readTemplateFilters(params: URLSearchParams): TemplateFilters {
  const event = option(eventLabels, params.get("eveniment"));
  const sub = option(subcategories, params.get("subcategorie"));
  const parent = sub && subcategories[sub][0];
  return {
    query: params.get("q") || "",
    event: event || parent,
    subcategory: !event || parent === event ? sub : "",
    style: option(styleLabels, params.get("stil")),
    color: option(coverColors, params.get("culoare")),
  };
}

export function templateParams(filters: TemplateFilters) {
  const params = new URLSearchParams();
  if (filters.event) params.set("eveniment", filters.event);
  if (filters.subcategory) params.set("subcategorie", filters.subcategory);
  if (filters.style) params.set("stil", filters.style);
  if (filters.color) params.set("culoare", filters.color);
  if (filters.query) params.set("q", filters.query);
  return params;
}

export function changeFilter(
  filters: TemplateFilters,
  key: keyof TemplateFilters,
  value: string,
): TemplateFilters {
  switch (key) {
    case "event":
      return { ...filters, event: option(eventLabels, value), subcategory: "" };
    case "subcategory": {
      const subcategory = option(subcategories, value);
      return {
        ...filters,
        subcategory,
        event: subcategory ? subcategories[subcategory][0] : filters.event,
      };
    }
    case "style":
      return { ...filters, style: option(styleLabels, value) };
    case "color":
      return { ...filters, color: option(coverColors, value) };
    case "query":
      return { ...filters, query: value };
  }
}

// Count each alternative with all the other filters applied. Changing the event
// also clears its subcategory, so neither constrains the event counts.
export function filterTemplates<T extends { id: InvitationDesign["template"] }>(
  results: readonly T[],
  filters: TemplateFilters,
) {
  const events = new Map<string, number>();
  const subs = new Map<string, number>();
  const styles = new Map<string, number>();
  const colors = new Map<string, number>();
  const increment = (map: Map<string, number>, key: string) =>
    map.set(key, (map.get(key) ?? 0) + 1);
  const items = results.filter(({ id }) => {
    const [sub, styleTags, colorTags] = templateTags[id];
    const event = subcategories[sub][0];
    const categoryMatches = !filters.event || event === filters.event;
    const subMatches = !filters.subcategory || sub === filters.subcategory;
    const styleMatches = !filters.style || styleTags.includes(filters.style);
    const colorMatches = !filters.color || colorTags.includes(filters.color);
    if (styleMatches && colorMatches) {
      increment(events, event);
      if (categoryMatches) increment(subs, sub);
    }
    if (!categoryMatches || !subMatches) return false;
    if (colorMatches) for (const style of styleTags) increment(styles, style);
    if (styleMatches) for (const color of colorTags) increment(colors, color);
    return styleMatches && colorMatches;
  });
  return { items, events, subs, styles, colors };
}
