import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import {
  applyInvitationTemplate,
  applyScene,
  createInitialSnapshot,
  invitationTemplates,
  type InvitationEditorSnapshot,
} from "@/lib/invitations/editor-model";
import { isScene } from "@/lib/invitations/scenes";
import { InvitationRenderer } from "./invitation-renderer";

function render(snapshot: InvitationEditorSnapshot, editor = false) {
  return renderToStaticMarkup(
    React.createElement(InvitationRenderer, {
      snapshot,
      resolveMedia: () => "",
      onAddCalendar: () => {},
      rsvpHref: "/guest/rsvp?token=test",
      ...(editor
        ? {
            onContentFocus: () => {},
            renderSectionFrame: ({ children }: { children: React.ReactNode }) =>
              React.createElement("div", { className: "editor" }, children),
          }
        : {}),
    }),
  );
}

describe("Invitation chapters", () => {
  it.each(invitationTemplates)(
    "preserves the editor frames and the guest actions for $id",
    ({ id, design }) => {
      const snapshot = createInitialSnapshot();
      const draft = applyInvitationTemplate(snapshot, design);
      const html = render(draft);
      const editor = render(draft, true);
      for (const markup of [html, editor]) {
        expect(markup.match(/data-invitation-section="[^"]+"/g)).toEqual(
          draft.sections.map((s) => 'data-invitation-section="' + s.type + '"'),
        );
        expect(markup.match(/data-folio="[^"]+"/g)).toHaveLength(7);
        expect(markup.match(/Adaugă în calendar/g)).toHaveLength(1);
        expect(markup).not.toContain('data-paper="intro"');
        if (isScene(id) && id !== "herbar")
          expect(markup.match(/data-textured="true"/g)).toHaveLength(3);
        if (id === "nocturne" || id === "herbar")
          expect(markup).not.toContain("data-chapter=");
        else
          expect(markup.match(/data-chapter="[^"]+"/g)).toEqual([
            'data-chapter="story"',
            'data-chapter="directions"',
            'data-chapter="reply"',
          ]);
      }
      expect(editor.match(/class="editor"/g)).toHaveLength(8);
      expect(html).toContain('href="/guest/rsvp?token=test"');
      expect(html).toContain("<summary");
      expect(html).toContain('role="timer"');
    },
  );
  it("honours reordering, hidden blocks, custom colour and gradients", () => {
    const draft = applyScene(createInitialSnapshot(), "luna");
    draft.design.surface = "#eeeedd";
    const [hero, story, countdown, schedule, places, reply, dress, faq] =
      draft.sections;
    draft.sections = [
      hero,
      story,
      schedule,
      places,
      countdown,
      reply,
      dress,
      faq,
    ];
    places.style.tone = "custom";
    places.style.backgroundColor = "#765432";
    reply.visible = false;
    dress.style.backgroundMode = "gradient";
    const html = render(draft);
    expect(html.match(/data-folio="sky"/g)).toHaveLength(4);
    expect(html).not.toContain("data-textured");
    expect(html).toContain("background-color:#765432");
    expect(html).toContain("linear-gradient(");
    expect(html).not.toContain('data-invitation-section="rsvp"');
    expect(html.match(/data-chapter="[^"]+"/g)).toEqual([
      'data-chapter="story"',
      'data-chapter="directions"',
      'data-chapter="story"',
      'data-chapter="reply"',
    ]);
  });
});

it("changes the stock cover without replacing the host's photo or colours", () => {
  const initial = createInitialSnapshot();
  const garden = invitationTemplates.find((entry) => entry.id === "garden")!;
  const draft = applyInvitationTemplate(initial, garden.design);
  expect(draft.sections[0].content.coverImage).toBe("");
  expect(draft.experience.panelColor).toBe(garden.design.accent);
  expect(initial.sections[0].content.coverImage).toContain("nocturne");
  initial.sections[0].content.coverImage = "/personal.webp";
  initial.experience.panelColor = "#123456";
  const custom = applyInvitationTemplate(initial, garden.design);
  expect(custom.sections[0].content.coverImage).toBe("/personal.webp");
  expect(custom.experience.panelColor).toBe("#123456");
});

it("updates sample content across illustrated and plain designs", () => {
  const initial = createInitialSnapshot();
  const classic = invitationTemplates.find((entry) => entry.id === "classic")!;
  const illustrated = applyScene(initial, "forum");
  illustrated.sections[1].content.body = "Textul meu";
  const plain = applyInvitationTemplate(illustrated, classic.design);
  expect(plain.sections[0].content.names).toBe(initial.sections[0].content.names);
  expect(plain.sections[0].content.title).toBe(initial.sections[0].content.title);
  const next = applyScene(plain, "safir");
  expect(next.sections[0].content.names).toBe(
    applyScene(initial, "safir").sections[0].content.names,
  );
  expect(next.sections[1].content.body).toBe("Textul meu");
});
