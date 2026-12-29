import { expect, it } from "vitest";
import { invitationExperienceSchema } from "@weddingos/contracts";
import { invitationExperienceFromResource } from "@/components/invitations/invitation-experience";
import {
  applyInvitationTemplate,
  createInitialSnapshot,
  invitationTemplates,
  serializeSnapshot,
  snapshotFromPersisted,
} from "./editor-model";
import { chooseOpening, openingOptions } from "./opening";
import { isScene } from "./scenes";

it.each(openingOptions)(
  "keeps %s through template changes and publication",
  (opening) => {
    let draft = createInitialSnapshot();
    const choice = chooseOpening(opening);
    Object.assign(draft.experience, choice);
    for (const { design } of invitationTemplates) {
      draft = applyInvitationTemplate(draft, design);
      const saved = serializeSnapshot(draft);
      const experience = invitationExperienceSchema.parse(
        saved.settings.experience,
      );
      const loaded = snapshotFromPersisted(saved.document.sections, {
        ...saved.settings,
        experience,
      });
      expect(loaded.experience, design.template).toMatchObject(choice);
      const guest = invitationExperienceFromResource({ ...saved, experience });
      expect(guest).toMatchObject(choice);
      expect(guest.scene).toBe(
        opening === "model" && isScene(design.template)
          ? design.template
          : undefined,
      );
    }
  },
);

it("changes the stock with the model but keeps hand-picked ink, wax and message", () => {
  const draft = createInitialSnapshot();
  const custom = {
    ...chooseOpening("matched"),
    sealStyle: "knot",
    monogram: "A & I",
    frontMessage: "Ne vedem în grădină",
    accentColor: "#3A4523",
  } as const;
  Object.assign(draft.experience, custom);
  const next = applyInvitationTemplate(
    draft,
    invitationTemplates.find((t) => t.id === "luna")!.design,
  );
  expect(next.experience.panelColor).not.toBe(draft.experience.panelColor);
  expect(
    invitationExperienceFromResource(serializeSnapshot(next)),
  ).toMatchObject({
    ...chooseOpening("matched"),
    sealStyle: custom.sealStyle,
    monogram: custom.monogram,
    message: custom.frontMessage,
    accentColor: custom.accentColor,
  });
});

it("resolves legacy openings without changing their style", () => {
  for (const style of ["envelope", "split_panels"]) {
    const guest = invitationExperienceFromResource({
      settings: { template: "luna", experience: { style, enabled: true } },
    });
    expect(guest.opening).toBeUndefined();
    expect(guest.scene).toBe(style === "envelope" ? "luna" : undefined);
    expect(guest.style).toBe(style);
  }
});
