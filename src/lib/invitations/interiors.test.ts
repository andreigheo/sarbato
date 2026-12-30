import { expect, it } from "vitest";
import {
  applyInvitationTemplate,
  applyScene,
  createInitialSnapshot,
  invitationTemplates,
  serializeSnapshot,
  snapshotFromPersisted,
  updateInvitationSection,
} from "./editor-model";
import { interiors, pageNotes } from "./interiors";
import { isScene, scenes } from "./scenes";
import { isOrizonturi } from "./orizonturi";

it("keeps all interior layouts and their editable examples intact on save", () => {
  expect(Object.keys(pageNotes).sort()).toEqual(
    invitationTemplates.map((t) => t.id).sort(),
  );
  const used = new Set<string>();
  for (const { id, design } of invitationTemplates) {
    const [family, venue, programme, dress, response] = pageNotes[id];
    used.add(family);
    const draft = applyInvitationTemplate(createInitialSnapshot(), design);
    const saved = serializeSnapshot(draft);
    const loaded = snapshotFromPersisted(
      saved.document.sections,
      saved.settings,
    );
    const [, , , agenda, places, reply, clothing, faq] = loaded.sections;
    expect(loaded.design.template, id).toBe(id);
    if (venue) expect(places.content.title, id).toBe(venue);
    if (programme) expect(agenda.content.title, id).toBe(programme);
    if (response) expect(reply.content.title, id).toBe(response);
    if (dress) expect(clothing.content.title, id).toBe(dress);
    if (isScene(id))
      expect(reply.content.buttonLabel, id).toBe(scenes[id].button);
    if (isOrizonturi(id)) {
      expect(faq.content.items, id).toHaveLength(2);
      expect(JSON.stringify(faq.content.items), id).not.toContain("2027");
    }
  }
  expect([...used].sort()).toEqual(Object.keys(interiors).sort());
});

it("retains the host's address, heading, questions and custom response label when changing the theme", () => {
  const draft = applyScene(createInitialSnapshot(), "schi");
  for (const [index, fields] of [
    [
      4,
      {
        title: "La noi",
        items: [{ name: "Cabana noastră", address: "Fundata", url: "" }],
      },
    ],
    [5, { buttonLabel: "Anunț familia" }],
    [7, { items: [{ question: "E departe?", answer: "Zece minute pe jos." }] }],
  ] as const) {
    const old = draft.sections[index];
    draft.sections[index] = updateInvitationSection(old, {
      content: { ...old.content, ...fields },
    });
  }
  const next = applyScene(draft, "bistro");
  expect(next.sections[4]).toEqual(draft.sections[4]);
  expect(next.sections[7]).toEqual(draft.sections[7]);
  expect(next.sections[5].content.buttonLabel).toBe("Anunț familia");
  expect(next.sections[3].content.title).toBe("Două prânzuri și o cafea");
});
