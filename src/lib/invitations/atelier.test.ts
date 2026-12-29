import { expect, it } from "vitest";
import {
  invitationTextures,
  invitationExperienceSchema,
} from "@weddingos/contracts";
import { invitationExperienceFromResource } from "@/components/invitations/invitation-experience";
import { artDirection, stationery } from "./atelier";
import { readTexture } from "./stock";
import {
  applyInvitationTemplate,
  createInitialSnapshot,
  invitationTemplates,
  serializeSnapshot,
  snapshotFromPersisted,
} from "./editor-model";
import { chooseOpening } from "./opening";

it("matches each gallery entry to a specific paper and die", () => {
  expect(Object.keys(stationery).sort()).toEqual(
    invitationTemplates.map((t) => t.id).sort(),
  );
  expect(new Set(Object.values(stationery).map(([m]) => m))).toEqual(
    new Set(invitationTextures.filter((m) => m !== "paper")),
  );
  expect(artDirection("bistro")).toMatchObject({
    material: "gingham",
    motif: "dine",
  });
  expect(artDirection("maramures")).toMatchObject({
    material: "oak",
    trim: "braid",
  });
  expect(artDirection("__proto__")).toEqual(artDirection("classic"));
  expect(readTexture("url(bad)")).toBe("paper");
});

it.each(invitationTextures)(
  "retains %s from the editor through publication and template changes",
  (texture) => {
    const snapshot = createInitialSnapshot();
    Object.assign(snapshot.experience, chooseOpening("matched"), { texture });
    const next = applyInvitationTemplate(
      snapshot,
      invitationTemplates.find((t) => t.id === "bistro")!.design,
    );
    const saved = serializeSnapshot(next);
    const experience = invitationExperienceSchema.parse(
      saved.settings.experience,
    );
    const loaded = snapshotFromPersisted(saved.document.sections, {
      ...saved.settings,
      experience,
    });
    expect(loaded.experience.texture).toBe(texture);
    expect(
      invitationExperienceFromResource(serializeSnapshot(loaded)).texture,
    ).toBe(texture);
  },
);
