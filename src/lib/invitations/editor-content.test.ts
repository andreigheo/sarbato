import { describe, expect, it } from "vitest";
import { createDefaultSection } from "./editor-model";
import {
  firstInvitationEditableField,
  invitationContentValue,
  removeInvitationItem,
  invitationEditableFields,
  setInvitationContentValue,
} from "./editor-content";

describe("invitation editor content registry", () => {
  it("exposes stable nested paths for repeated visible text", () => {
    const section = createDefaultSection("schedule", "schedule");
    expect(invitationEditableFields(section).map((field) => field.path)).toContain(
      "items.0.title",
    );
  });

  it("updates a nested field without mutating the source", () => {
    const section = createDefaultSection("faq", "faq");
    const next = setInvitationContentValue(
      section.content,
      "items.0.answer",
      "Răspuns nou",
    );
    expect(invitationContentValue(next, "items.0.answer")).toBe("Răspuns nou");
    expect(invitationContentValue(section.content, "items.0.answer")).not.toBe(
      "Răspuns nou",
    );
  });

  it("chooses a valid direct field when editor selection moves to another section", () => {
    const contact = createDefaultSection("contact", "contact");
    expect(firstInvitationEditableField(contact)).toMatchObject({
      path: "title",
      direct: true,
    });
  });
});

it("keeps the correct row styles after deleting a repeated item", () => {
  const later = { mobile: { fontSize: 24 } };
  const content = {
    items: [{ title: "Prima" }, { title: "A doua" }],
    textStyles: {
      "items.0.title": { mobile: { fontSize: 18 } },
      "items.1.title": later,
      title: { all: { fontSize: 42 } },
    },
  };
  expect(removeInvitationItem(content, 0)).toEqual({
    items: [content.items[1]],
    textStyles: { "items.0.title": later, title: content.textStyles.title },
  });
});
