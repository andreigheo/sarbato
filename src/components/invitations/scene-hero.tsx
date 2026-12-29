import { artDirection } from "@/lib/invitations/atelier";
import { Engraving } from "./engraving";
import { invitationPrint } from "@/lib/invitations/orizonturi";
import { isJourney } from "@/lib/invitations/journeys";
import { JourneyMark } from "./journey-mark";
import { ArrowRight, Calendar, ChevronDown, MapPin } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";
import {
  text,
  type InvitationDesign,
  type InvitationContent,
} from "@/lib/invitations/editor-model";
import { isCollectionScene } from "@/lib/invitations/collection";
import {
  scenes,
  hasSeparateBackdrop,
  sceneImage,
  sceneHue,
  type Scene,
} from "@/lib/invitations/scenes";
import { InvitationPage } from "./invitation-pages";
import s from "./scene.module.css";
import detail from "./scene-original.module.css";

export function SceneHero({
  id,
  design,
  content,
  edit,
  action,
  agenda,
  editorMode,
  calendar,
  image,
}: {
  id: Scene;
  design: InvitationDesign;
  content: InvitationContent;
  edit: (key: string, fallback?: string, formatted?: ReactNode) => ReactNode;
  action: ReactNode;
  agenda?: string;
  editorMode?: boolean;
  calendar?: ReactNode;
  image: string;
}) {
  const { portrait, motif, focus, borderSpace } = artDirection(id);
  const names = text(content.names).trim();
  const original = hasSeparateBackdrop(id);
  const prism = id === "prisma";
  const words = names.split(/\s+/);
  const size = Math.max(...words.map((w) => w.length), 1);
  const short = words.length <= 3 && names.length < 24;
  const uppercase = [
    "vinil",
    "solar",
    "catifea",
    "sprint",
    "arcade",
    "gambit",
    "jazz",
    "gol",
    "plan",
    "premii",
  ].includes(id);
  const large = !original
    ? id === "confetti"
      ? 16
      : 17.5
    : id === "luna"
      ? 24
      : prism
        ? 18.5
        : 21;
  const scale = Math.min(
    large,
    (uppercase ? 110 : prism ? 138 : 122) / size,
    short ? large : 51 / Math.sqrt(names.length),
  );
  const date = (
    <>
      {edit("date")}
      {text(content.hour) && id !== "herbar" && <> · {edit("hour")}</>}
    </>
  );
  const venue = (
    <>
      {id === "herbar" && text(content.hour) && <>Ora {edit("hour")} · </>}
      {edit("venue")}
    </>
  );
  const formatted = () => {
    if (id === "catalog" && names.startsWith("Clasa a "))
      return <>Clasa <br />{names.slice(6)}</>;
    if (prism && words.length === 3 && short && /^\d{4}$/.test(words[2]))
      return (
        <>
          {words[0]} <br />
          {words[1]} <br />
          <strong style={{ color: design.accent }}>{words[2]}</strong>
        </>
      );
    const pair = names.split(/\s*&\s*/);
    if (
      (id === "herbar" ||
        id === "timp" ||
        id === "kintsugi" ||
        id === "jubileu" ||
        id === "argint" ||
        id === "safir" ||
        (isCollectionScene(id) && scenes[id].event === "wedding")) &&
      pair.length === 2
    )
      return (
        <>
          {pair[0]}
          <em> &amp; </em>
          <br />
          {pair[1]}
        </>
      );
    return names;
  };
  const more =
    image || content.title || content.subtitle ? (
      <div
        className={s.more}
        style={{ backgroundColor: design.surface, color: design.text }}
      >
        {image && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={image}
            alt={text(content.imageAlt)}
            loading="lazy"
            style={{
              objectPosition: `${content.focalX}% ${content.focalY}%`,
            }}
          />
        )}
        {text(content.title) && <h2>{edit("title")}</h2>}
        {text(content.subtitle) && <p>{edit("subtitle")}</p>}
      </div>
    ) : null;
  return (
    <>
      <div
        className={original ? `${s.canvas} ${detail.original}` : s.canvas}
        data-scene={id}
        data-portrait={portrait === "frame" ? undefined : portrait}
        data-print={invitationPrint(id)}
        data-collection={isCollectionScene(id) || undefined}
        data-journey={isJourney(id) || undefined}
        data-artwork={original ? undefined : "object"}
        style={
          {
            "--hue": `${sceneHue(content.sceneHue)}deg`,
            "--foil": scenes[id].foil,
            "--art": sceneImage(id, 2),
            "--portrait": sceneImage(id, 0),
            "--border-space": `${borderSpace}cqw`,
            "--focus": `${focus}%`,
            "--stock": design.surface,
            color: design.text,
            backgroundColor: design.background,
            fontFamily:
              design.headingFont === "display"
                ? "var(--font-fraunces), Georgia, serif"
                : "var(--font-inter), sans-serif",
          } as CSSProperties
        }
      >
        <div className={s.card}>
          {portrait !== "frame" && (
            <div className={s.portrait} aria-hidden="true">
              {portrait === "ink" && <Engraving motif={motif} />}
            </div>
          )}
          <div
            className={s.heading}
            data-extended={!short || size > 7 || undefined}
          >
            {id === "luna" && (
              <div className={s.intro}>
                {edit("introLabel", "Vă invităm la")}
              </div>
            )}
            <div className={s.kicker}>
              {prism && <b aria-hidden>{"////"}</b>}
              {edit("eyebrow")}
            </div>
            <h1 style={{ fontSize: `${Math.max(5.5, scale)}cqw` }}>
              {edit("names", "", formatted())}
            </h1>
          </div>
          {!prism && original && (
            <div data-part="rule" className={s.rule} aria-hidden>
              {id === "herbar" ? "❧" : "★"}
            </div>
          )}
          <div data-part="details" className={s.details}>
            {portrait === "frame" && isJourney(id) && <JourneyMark id={id} />}
            <div>
              {prism && <Calendar aria-hidden />}
              {date}
            </div>
            <div>
              {prism && <MapPin aria-hidden />}
              {venue}
            </div>
          </div>
          <div data-part="actions" className={s.actions}>
            {action && (
              <div className={s.rsvp}>
                {action}
                {prism && <ArrowRight aria-hidden />}
              </div>
            )}
            {agenda && text(content.agendaLabel) && (
              <a href={editorMode ? undefined : `#${agenda}`}>
                {edit("agendaLabel")}
                {id === "herbar" && <ChevronDown aria-hidden />}
              </a>
            )}
            {calendar}
          </div>
        </div>
      </div>
      {more && (
        <InvitationPage
          design={design}
          hue={content.sceneHue}
          motif="intro"
          chapter="intro"
        >
          {more}
        </InvitationPage>
      )}
    </>
  );
}
