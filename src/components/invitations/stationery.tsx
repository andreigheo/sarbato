import type { CSSProperties, Ref } from "react";
import {
  isScene,
  scenes,
  sceneImage,
  sceneHue,
} from "@/lib/invitations/scenes";
import { invitationPrint, orizonturiSans } from "@/lib/invitations/orizonturi";
import { artDirection } from "@/lib/invitations/atelier";
import { readTexture } from "@/lib/invitations/stock";
import { Engraving } from "./engraving";
import { SceneAction } from "./scene-action";
import { sceneDirection } from "@/lib/invitations/scene-direction";
import { WaxSeal } from "./wax-seal";
import {
  readableTextColor,
  type CinematicRevealSettings,
} from "./invitation-experience";
import s from "./stationery.module.css";

type Paper = Pick<
  CinematicRevealSettings,
  | "opening"
  | "template"
  | "texture"
  | "panelColor"
  | "accentColor"
  | "backgroundColor"
  | "sealStyle"
  | "hue"
> & {
  monogram?: string | null;
  coverImageUrl?: string | null;
};

export function invitationInitials(name: string) {
  return (
    name
      .split(/\s+(?:&|și)\s+/i)
      .map((part) => Array.from(part.trim())[0])
      .slice(0, 2)
      .join("")
      .toLocaleUpperCase("ro") || "✧"
  );
}

export function Envelope({
  paper, name, moving = false,
}: { paper: Paper; name: string; moving?: boolean }) {
  const direction = sceneDirection(paper.template ?? "");
  const card = paper.opening === "model";
  const panels = paper.opening === "panels";
  const id = paper.template ?? "";
  const { material: automatic, cut, trim, motif } = artDirection(id);
  const texture = readTexture(paper.texture);
  const material = texture === "paper" ? automatic : texture;
  const scene = isScene(id) ? id : undefined;
  const monogram = paper.monogram?.trim() || invitationInitials(name);
  const photo = paper.coverImageUrl;
  const glass =
    id === "nocturne" ? 'url("/invitation-art/nocturne-glass.webp")' : "none";
  return (
    <span
      className={s.packet}
      data-card={card ? id : undefined}
      data-move={moving ? direction[0] : undefined}
      data-kind={card ? id : panels ? "panels" : trim}
      data-cut={cut}
      data-material={material}
      data-reveal-panels={panels || undefined}
      data-stock={paper.texture}
      data-reveal-envelope={card || panels ? undefined : true}
      aria-hidden
      style={
        {
          "--paper": paper.panelColor,
          "--fiber":
            material === "smooth"
              ? "none"
              : `var(--fiber-${material}, url("/invitation-art/stocks/${material}.webp"))`,
          "--foil": paper.accentColor,
          "--check-ink": scene ? scenes[scene].foil : paper.accentColor,
          "--stock": paper.backgroundColor,
          "--ink": readableTextColor(paper.backgroundColor),
          "--paper-ink": readableTextColor(paper.panelColor),
          "--art": scene ? sceneImage(scene, 0) : glass,
          "--register": direction[3] + "%",
          "--picture": scene ? sceneImage(scene, 1) : "none",
          "--tint": sceneHue(paper.hue) + "deg",
        } as CSSProperties
      }
    >
      <span className={s.back} />
      {!card && !panels && (
        <span className={s.lining} data-reveal-envelope-flap-back />
      )}
      <span className={s.letter} data-reveal-letter>
        {photo ? (
          <span
            className={s.photo}
            style={{ backgroundImage: "url(" + JSON.stringify(photo) + ")" }}
          />
        ) : null}
        {!scene && !photo && <span className={s.initials}>{monogram}</span>}
        {moving && !photo && (
          <span className={s.film}>
            <SceneAction direction={direction} accent={paper.accentColor} />
          </span>
        )}
      </span>
      {panels && (
        <>
          <span className={s.left} />
          <span className={s.right} />
          <span
            className={s.clasp}
            data-long={monogram.length > 3 || undefined}
          >
            {monogram}
          </span>
        </>
      )}
      {!card && !panels && (
        <>
          <span className={s.pocket} />
          <span className={s.flap} data-reveal-envelope-flap>
            <span className={s.imprint}>
              <Engraving motif={motif} />
            </span>
          </span>
          <span className={s.band} />
          {(trim === "post" || trim === "ticket") && (
            <span className={s.stamp}>
              {scene || id === "nocturne" ? (
                <span className={s.print} />
              ) : (
                <span className={s.star}>✧</span>
              )}
            </span>
          )}
          <span className={s.seal}>
            <WaxSeal
              sealStyle={paper.sealStyle}
              monogram={monogram}
              color={paper.accentColor}
            />
          </span>
        </>
      )}
    </span>
  );
}

export function Stationery({
  settings,
  opening,
  titleId,
  open,
  buttonRef,
  skip,
}: {
  settings: CinematicRevealSettings;
  opening: boolean;
  titleId: string;
  open: () => void;
  buttonRef: Ref<HTMLButtonElement>;
  skip?: () => void;
}) {
  const note =
    settings.occasion && settings.message === "O invitație pentru voi"
      ? settings.occasion
      : settings.message;
  const name = settings.headline || settings.message;
  const id = settings.template ?? "";
  return (
    <div
      className={s.table}
      data-moving={opening || undefined}
      data-print={invitationPrint(id)}
      data-sans={
        orizonturiSans.has(id) ||
        id === "minimal" ||
        id === "prisma" ||
        undefined
      }
    >
      <p className={s.guest}>{settings.recipientLabel}</p>
      <p className={s.name} id={titleId}>
        {name}
      </p>
      <button
        className={s.open}
        type="button"
        ref={buttonRef}
        disabled={opening}
        onClick={open}
      >
        <Envelope paper={settings} name={name} moving={opening} />
        <span className={s.action}>
          {settings.opening === "matched"
            ? "Deschide plicul"
            : "Deschide invitația"}
        </span>
      </button>
      {note !== name && <p className={s.note}>{note}</p>}
      {skip && (
        <button
          className={s.skip}
          type="button"
          onClick={skip}
          disabled={opening}
        >
          Sari peste introducere
        </button>
      )}
    </div>
  );
}
