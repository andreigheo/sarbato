import { invitationTemplates, type InvitationDesign } from "./editor-model";

export type TemplateId = InvitationDesign["template"];
export type Template = (typeof invitationTemplates)[number];

const templates = new Map(invitationTemplates.map((t) => [t.id, t]));

export function readChoices(raw: string | null, limit = templates.size) {
  const valid = new Set<TemplateId>();
  if (raw) {
    try {
      const ids = JSON.parse(raw);
      if (Array.isArray(ids)) {
        for (const id of ids) {
          if (templates.has(id)) valid.add(id);
          if (valid.size === limit) break;
        }
      }
    } catch {
      // Ignore old or damaged browser data.
    }
  }
  return [...valid];
}

export function chosenTemplates(ids: TemplateId[]) {
  return ids.flatMap((id) => templates.get(id) ?? []);
}

export function toggleChoice(ids: TemplateId[], id: TemplateId) {
  return ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id];
}
