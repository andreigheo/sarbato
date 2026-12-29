import { describe, expect, it } from "vitest";
import { createDefaultSection } from "./editor-model";
import { editInvitationSection } from "./editor-event-date";

describe("dates in the invitation editor", () => {
  const hero = createDefaultSection("hero", "cover");
  const timer = createDefaultSection("countdown", "timer");
  const change = (date: string) =>
    editInvitationSection([hero, timer], hero.id, {
      content: { ...hero.content, date },
    });

  it.each(["16 august 2030", "16.08.2030", "2030-08-16"])(
    "links %s and keeps the local hour",
    (date) => {
      const [cover, countdown] = change(date);
      expect(cover.content.date).toBe(date);
      expect(countdown.content.date).toBe("2030-08-16T16:00");
      expect(timer.content.date).toBe("2027-09-12T16:00");
    },
  );

  it("keeps a custom inscription and ignores partial or invalid dates", () => {
    for (const date of ["29 februarie 2030", "1 mai 20", "La apus"]) {
      expect(change(date)[1]).toBe(timer);
    }
    const sections = change("La apus");
    const [cover] = editInvitationSection(sections, timer.id, {
      content: { ...timer.content, date: "2030-08-16T19:00" },
    });
    expect(cover.content.date).toBe("La apus");
  });

  it("updates a matching cover from the countdown without adding an unwanted hour", () => {
    const [cover] = editInvitationSection([hero, timer], timer.id, {
      content: { ...timer.content, date: "2030-08-16T19:00" },
    });
    expect(cover.content.date).toBe("16 august 2030");
    expect(cover.content.hour).toEqual(hero.content.hour);
  });

  it("keeps multiple countdowns independent", () => {
    const extra = createDefaultSection("countdown", "another");
    const [, first, second] = editInvitationSection(
      [hero, timer, extra],
      hero.id,
      {
        content: { ...hero.content, date: "16 august 2030" },
      },
    );
    expect(first).toBe(timer);
    expect(second).toBe(extra);
  });
});
