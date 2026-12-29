import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import {
  applyScene,
  createInitialSnapshot,
  type InvitationEditorSnapshot,
} from "@/lib/invitations/editor-model";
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

describe("Herbar paper", () => {
  it.each([true, false])(
    "preserves order and all sections on grouped sheets (editor %s)",
    (editor) => {
      const draft = applyScene(createInitialSnapshot(), "herbar");
      draft.sections[0].content.title = "Ne căsătorim";
      draft.sections[1].content.body = "O poveste foarte lungă. ".repeat(20);
      const html = render(draft, editor);
      expect(html.match(/data-paper="[^"]+"/g)).toEqual([
        'data-paper="intro"',
        'data-paper="story"',
        'data-paper="schedule"',
        'data-paper="rsvp"',
      ]);
      expect(html.match(/data-invitation-section="[^"]+"/g)).toEqual(
        draft.sections.map((s) => 'data-invitation-section="' + s.type + '"'),
      );
      expect(html).toContain("Ne căsătorim");
      expect(html).toContain("O poveste foarte lungă.");
      if (editor) expect(html.match(/class="editor"/g)).toHaveLength(8);
      else expect(html).toContain('href="/guest/rsvp?token=test"');
    },
  );

  it("uses visible neighbours and respects a custom background", () => {
    const draft = applyScene(createInitialSnapshot(), "herbar");
    draft.sections[1].visible = false;
    draft.sections[3].style.backgroundMode = "gradient";
    const html = render(draft);
    expect(html).not.toContain('data-paper="story"');
    expect(html).toContain('data-paper="countdown"');
    expect(html).not.toContain('data-paper="schedule"');
    expect(html).toContain('data-paper="locations"');
    expect(html).toContain("linear-gradient(");
  });

  it("does not add wedding stationery to other themes", () => {
    expect(render(applyScene(createInitialSnapshot(), "luna"))).not.toContain(
      "data-paper=",
    );
  });
});
