import { artDirection } from "@/lib/invitations/atelier";
import { pageNotes, storyCrops } from "@/lib/invitations/interiors";
import { Engraving } from "./engraving";
import { invitationPrint } from "@/lib/invitations/orizonturi";
import { isJourney } from "@/lib/invitations/journeys";
import { JourneyMark } from "./journey-mark";
import { isEdition } from "@/lib/invitations/editions";
import { isCollectionScene } from "@/lib/invitations/collection";
import * as React from "react";
import type {
  InvitationDesign,
  InvitationSection,
} from "@/lib/invitations/editor-model";
import {
  isScene,
  scenes,
  sceneHue,
  sceneImage,
} from "@/lib/invitations/scenes";
import { HerbarPaper } from "./herbar-paper";
import { ensureReadableTextColor } from "./invitation-experience";
import styles from "./invitation-pages.module.css";

// Only neighbouring blocks share a sheet. A custom background ends the sheet.
export function chapter(section: InvitationSection) {
  if (
    section.type === "hero" ||
    section.style.backgroundMode !== "solid" ||
    section.style.tone !== "plain"
  )
    return null;
  switch (section.type) {
    case "story":
    case "countdown":
      return "story";
    case "schedule":
    case "locations":
      return "directions";
    case "rsvp":
    case "dress_code":
    case "faq":
      return "reply";
    default:
      return section.id;
  }
}

export function invitationPages(
  sections: InvitationSection[],
  design: InvitationDesign,
  render: (section: InvitationSection) => React.ReactNode,
) {
  if (design.template === "nocturne") return sections.map(render);
  const hue = sections.find((section) => section.type === "hero")?.content
    .sceneHue;
  const pages: React.ReactNode[] = [];
  let pageIndex = 0;
  for (let i = 0; i < sections.length;) {
    const first = sections[i];
    const group = chapter(first);
    if (!group) {
      pages.push(render(first));
      i++;
      continue;
    }
    const start = i++;
    while (i < sections.length && chapter(sections[i]) === group) i++;
    pages.push(
      <InvitationPage
        key={first.id}
        design={design}
        hue={hue}
        motif={first.type}
        chapter={group}
        index={pageIndex++}
      >
        {sections.slice(start, i).map(render)}
      </InvitationPage>,
    );
  }
  return pages;
}

export function InvitationPage(props: {
  design: InvitationDesign;
  hue: unknown;
  motif: string;
  chapter: string;
  index?: number;
  children: React.ReactNode;
}) {
  const { design, hue, chapter, children, index = 0 } = props;
  const id = design.template;
  if (id === "herbar") return <HerbarPaper {...props} />;
  const illustrated = isScene(id);
  const { motif, portrait, replyFocus } = artDirection(id);
  const intro = chapter === "intro";
  const crop = chapter === "story" ? storyCrops[id] : undefined;
  const drawing = chapter === "story" ? frontispieces[id] : undefined;
  const foil = illustrated ? scenes[id].foil : design.accent;
  return (
    <div
      className={styles.page}
      data-theme={id}
      data-interior={pageNotes[id]?.[0]}
      data-portrait={portrait === "frame" ? undefined : portrait}
      data-print={invitationPrint(id)}
      data-collection={isCollectionScene(id) || undefined}
      data-edition={isEdition(id) || undefined}
      data-journey={isJourney(id) || undefined}
      data-chapter={chapter}
      data-illustrated={illustrated}
      data-textured={
        (illustrated &&
          design.surface.toLowerCase() === scenes[id].surface.toLowerCase()) ||
        undefined
      }
      style={
        {
          "--stock": design.surface,
          "--reply-focus": `${replyFocus}%`,
          "--sprig": 'url("/invitation-art/olive-sprig.svg")',
          "--ink": ensureReadableTextColor(design.surface, design.text),
          "--foil": foil,
          "--tint": sceneHue(hue) + "deg",
          "--title-font":
            design.headingFont === "display"
              ? "var(--font-fraunces), Georgia, serif"
              : "var(--font-inter), sans-serif",
          ...(illustrated
            ? {
                "--opened": sceneImage(id, 2),
                "--closed": sceneImage(id, 0),
                "--moving": sceneImage(id, 1),
              }
            : {}),
        } as React.CSSProperties
      }
    >
      {!intro && (
        <div
          className={
            drawing ? styles.plate + " " + styles.engraving : styles.plate
          }
          style={crop ? { backgroundPositionY: crop[0] + "%", height: crop[1] + "cqw" } : undefined}
          aria-hidden="true"
        >
          {chapter === "directions" && isJourney(id) && (
            <Engraving motif={motif} interior={pageNotes[id]?.[0]} />
          )}
          {chapter === "reply" && portrait !== "frame" && isJourney(id) && (
            <JourneyMark id={id} />
          )}
          {drawing && (
            <svg
              viewBox="0 0 220 84"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              {drawing}
            </svg>
          )}
          {id === "editorial" && (
            <span>{String(index + 1).padStart(2, "0")}</span>
          )}
          {id === "classic" && (
            <svg viewBox="0 0 160 42" fill="none" stroke="currentColor">
              <path d="M1 22Q14 19 24 24C80 50 76 1 57 11S74 44 80 2C86 44 122 21 103 11S80 50 136 24Q146 19 159 22" />
              <path
                d="M18 22Q34 34 49 33M142 22Q126 34 111 33M80 20L85 30L80 40L75 30Z"
                fill="currentColor"
              />
            </svg>
          )}
        </div>
      )}
      {children}
      {!intro && (
        <div className={styles.tail} aria-hidden="true">
          {chapter === "reply" && portrait === "frame" && isJourney(id) && <JourneyMark id={id} />}
        </div>
      )}
    </div>
  );
}

// Linework for the opening of the story, between the cover and the programme.
const frontispieces: Partial<
  Record<InvitationDesign["template"], React.ReactNode>
> = {
  timp: (
    <>
      <circle cx="110" cy="42" r="31" />
      <circle cx="110" cy="42" r="26" />
      {Array.from({ length: 12 }, (_, i) => (
        <path key={i} d="M110 19v3" transform={`rotate(${i * 30} 110 42)`} />
      ))}
      <path d="M98 31l12 11 15-9 M9 42h46m110 0h46" />
      <path
        fill="currentColor"
        d="M67 34l2 6 6 2-6 2-2 6-2-6-6-2 6-2ZM153 34l2 6 6 2-6 2-2 6-2-6-6-2 6-2Z"
      />
    </>
  ),
  catifea: (
    <>
      <path d="M2 66H218M28 66L47 45L64 66V31L88 49V23L110 5L132 23V49L156 31V66L173 45L192 66M40 66L47 58L54 66M166 66L173 58L180 66M72 66V47L94 64V27L110 13L126 27V64L148 47V66" />
      <path d="M110 16V66M97 26L110 66L123 26M98 46L110 66L122 46M68 73H152" />
    </>
  ),
  vinil: (
    <>
      {Array.from({ length: 41 }, (_, i) => (
        <path
          key={i}
          strokeWidth="2.6"
          d={`M${10 + i * 5} 42v${1 + Math.round(34 * Math.sin((i * Math.PI) / 40) * Math.pow(Math.cos(i * 0.63), 2))}`}
          transform={`translate(0 ${-Math.round(17 * Math.sin((i * Math.PI) / 40) * Math.pow(Math.cos(i * 0.63), 2))})`}
        />
      ))}
      <path
        fill="currentColor"
        d="M70 7l2 8 7 2-7 2-2 8-2-8-7-2 7-2ZM162 58l1 5 5 1-5 1-1 6-1-6-5-1 5-1Z"
      />
    </>
  ),
  orbita: (
    <>
      {[-38, 0, 38].map((angle) => (
        <ellipse
          key={angle}
          cx="110"
          cy="42"
          rx="50"
          ry="15"
          transform={`rotate(${angle} 110 42)`}
        />
      ))}
      <circle cx="110" cy="42" r="8" fill="currentColor" />
      <circle cx="147" cy="18" r="3" fill="currentColor" />
    </>
  ),
  prisma: (
    <>
      <path d="M7 64H61L112 8L159 64H213M81 64L128 8L177 64M64 64L87 29L112 55L137 35L160 64" />
      <path
        fill="currentColor"
        opacity=".34"
        d="M61 64L112 8L98 64ZM112 55L137 35L160 64Z"
      />
    </>
  ),
  zbor: (
    <>
      <path
        strokeDasharray="3 5"
        d="M4 62C44 16 72 77 103 59S74 27 81 53S124 73 147 47"
      />
      <path d="M113 28L205 7L166 59L151 38L113 28L205 7L151 38L144 57L157 47" />
      <path fill="currentColor" opacity=".15" d="M151 38L205 7L166 59Z" />
    </>
  ),
  solar: (
    <>
      <path d="M2 62H218M36 69H184M65 76H155M12 61L51 39L80 58L142 42L162 48L179 35L212 62" />
      <path fill="currentColor" d="M75 48A35 35 0 0 1 144 37L80 53Z" />
      {Array.from({ length: 13 }, (_, i) => (
        <path
          key={i}
          d="M110 3v6"
          transform={`rotate(${i * 15 - 90} 110 49)`}
        />
      ))}
    </>
  ),
};
