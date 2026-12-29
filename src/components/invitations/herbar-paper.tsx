import * as React from "react";
import type { InvitationDesign } from "@/lib/invitations/editor-model";
import { scenes, sceneHue, sceneImage } from "@/lib/invitations/scenes";
import paper from "./herbar-paper.module.css";

export function HerbarPaper({
  design,
  hue,
  motif,
  children,
}: {
  design: InvitationDesign;
  hue: unknown;
  motif: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={paper.sheet}
      data-paper={motif}
      style={
        {
          "--paper-art": sceneImage("herbar", 2),
          "--paper-seal": sceneImage("herbar", 0),
          "--paper-hue": sceneHue(hue) + "deg",
          "--paper-font":
            design.headingFont === "display"
              ? "var(--font-fraunces), Georgia, serif"
              : "var(--font-inter), sans-serif",
          "--paper-foil": scenes.herbar.foil,
        } as React.CSSProperties
      }
    >
      <div className={paper.stock} aria-hidden="true">
        <i />
      </div>
      {design.surface.toLowerCase() !== scenes.herbar.surface.toLowerCase() && (
        <div
          className={paper.tint}
          aria-hidden="true"
          style={{ backgroundColor: design.surface }}
        />
      )}
      {motif === "intro" && <Rings />}
      {motif === "rsvp" && <div aria-hidden="true" className={paper.seal} />}
      {children}
    </div>
  );
}

function Rings() {
  return (
    <svg
      className={paper.rings}
      aria-hidden="true"
      viewBox="0 0 170 66"
      fill="none"
      stroke="currentColor"
    >
      {[false, true].map((mirror) => (
        <g
          key={String(mirror)}
          transform={mirror ? "translate(170 0) scale(-1 1)" : undefined}
        >
          <path d="M56 54Q26 55 10 27M32 46Q21 39 22 20M38 49Q30 42 39 31M26 42Q17 38 6 40" />
          <g fill="currentColor" stroke="none">
            <path d="M17 37Q3 33 2 19Q15 23 17 37M23 32Q16 22 23 11Q29 19 23 32M36 40Q35 28 45 24Q45 33 36 40M30 46Q19 40 9 47Q19 53 30 46M46 53Q35 49 24 57Q36 61 46 53" />
            <circle cx="7" cy="40" r="2" />
            <circle cx="31" cy="24" r="2.3" />
          </g>
          <path d="M27 39Q27 29 31 24" />
        </g>
      ))}
      <g strokeWidth="1.25">
        <circle cx="72" cy="34" r="22" />
        <circle cx="72" cy="34" r="19" />
        <circle cx="98" cy="34" r="22" />
        <circle cx="98" cy="34" r="19" />
      </g>
      <path
        d="M85 0Q86 7 92 8Q86 9 85 16Q84 9 78 8Q84 7 85 0"
        fill="currentColor"
      />
    </svg>
  );
}
