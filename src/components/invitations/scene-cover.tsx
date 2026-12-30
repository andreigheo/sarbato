import { isMeleag } from "@/lib/invitations/meleag";
import { isVatra } from "@/lib/invitations/vatra";
import { isTinda } from "@/lib/invitations/tinda";
import { isSezatoare } from "@/lib/invitations/sezatoare";
import { isUlita } from "@/lib/invitations/ulita";
import { isColina } from "@/lib/invitations/colina";
import { isPoiana } from "@/lib/invitations/poiana";
import { isLivret } from "@/lib/invitations/livret";
import { isMerinde } from "@/lib/invitations/merinde";
import { isGusturi } from "@/lib/invitations/gusturi";
import { isObste } from "@/lib/invitations/obste";
import { isPuls } from "@/lib/invitations/puls";
import prilejMotion from "./prilejuri-motion.module.css";
import { isPrilej, isOrizonturi, invitationPrint, orizonturiSans } from "@/lib/invitations/orizonturi";
import meleagMotion from "./meleag-motion.module.css";
import vatraMotion from "./vatra-motion.module.css";
import tindaMotion from "./tinda-motion.module.css";
import sezatoareMotion from "./sezatoare-motion.module.css";
import ulitaMotion from "./ulita-motion.module.css";
import colinaMotion from "./colina-motion.module.css";
import poianaMotion from "./poiana-motion.module.css";
import livretMotion from "./livret-motion.module.css";
import merindeMotion from "./merinde-motion.module.css";
import gusturiMotion from "./gusturi-motion.module.css";
import obsteMotion from "./obste-motion.module.css";
import pulsMotion from "./puls-motion.module.css";
import orizonturiMotion from "./orizonturi-motion.module.css";
import { isDatini } from "@/lib/invitations/datini";
import datiniMotion from "./datini-motion.module.css";
import { isRost } from "@/lib/invitations/rost";
import rostMotion from "./rost-motion.module.css";
import { isDor } from "@/lib/invitations/dor";
import dorMotion from "./dor-motion.module.css";
import { isOnda } from "@/lib/invitations/onda";
import ondaMotion from "./onda-motion.module.css";
import { isGala } from "@/lib/invitations/gala";
import galaMotion from "./gala-motion.module.css";
import { isPrism } from "@/lib/invitations/prism";
import prismMotion from "./prism-motion.module.css";
import { isRitm } from "@/lib/invitations/ritm";
import ritmMotion from "./ritm-motion.module.css";
import { isSuita } from "@/lib/invitations/suita";
import suitaMotion from "./suita-motion.module.css";
import { isScena } from "@/lib/invitations/scena";
import scenaMotion from "./scena-motion.module.css";
import { isCent } from "@/lib/invitations/cent";
import centMotion from "./cent-motion.module.css";
import { isAtlas } from "@/lib/invitations/atlas";
import atlasMotion from "./atlas-motion.module.css";
import { isSalon } from "@/lib/invitations/salon";
import salon from "./salon-motion.module.css";
import { isCeremony } from "@/lib/invitations/ceremonies";
import ceremony from "./ceremony-motion.module.css";
import { isFantasy } from "@/lib/invitations/fantasies";
import fantasy from "./fantasy-motion.module.css";
import { isJourney } from "@/lib/invitations/journeys";
import journey from "./journey-motion.module.css";
import { ArrowUp } from "lucide-react";
import { useLayoutEffect, useRef, type CSSProperties, type Ref } from "react";
import { isEdition } from "@/lib/invitations/editions";
import motion from "./edition-motion.module.css";
import { isCollectionScene } from "@/lib/invitations/collection";
import {
  scenes,
  hasSeparateBackdrop,
  sceneImage,
  type Scene,
} from "@/lib/invitations/scenes";
import type { CinematicRevealSettings } from "./invitation-experience";
import s from "./scene.module.css";
import detail from "./scene-original.module.css";
import copy from "./scene-cover-text.module.css";
import { sceneDirection } from "@/lib/invitations/scene-direction";
import { SceneAction } from "./scene-action";
import action from "./scene-action.module.css";

function motionClass(id: Scene) {
  if (!isJourney(id)) return motion.scene;
  if (isMeleag(id)) return `${journey.scene} ${meleagMotion.scene}`;
  if (isVatra(id)) return `${journey.scene} ${vatraMotion.scene}`;
  if (isTinda(id)) return `${journey.scene} ${tindaMotion.scene}`;
  if (isSezatoare(id)) return `${journey.scene} ${sezatoareMotion.scene}`;
  if (isUlita(id)) return `${journey.scene} ${ulitaMotion.scene}`;
  if (isColina(id)) return `${journey.scene} ${colinaMotion.scene}`;
  if (isPoiana(id)) return `${journey.scene} ${poianaMotion.scene}`;
  if (isLivret(id)) return `${journey.scene} ${livretMotion.scene}`;
  if (isMerinde(id)) return `${journey.scene} ${merindeMotion.scene}`;
  if (isGusturi(id)) return `${journey.scene} ${gusturiMotion.scene}`;
  if (isObste(id)) return `${journey.scene} ${obsteMotion.scene}`;
  if (isPuls(id)) return `${journey.scene} ${pulsMotion.scene}`;
  if (isPrilej(id)) return `${journey.scene} ${prilejMotion.scene}`;
  if (isOrizonturi(id)) return `${journey.scene} ${orizonturiMotion.scene}`;
  if (isDatini(id)) return `${journey.scene} ${datiniMotion.scene}`;
  if (isRost(id)) return `${journey.scene} ${rostMotion.scene}`;
  if (isDor(id)) return `${journey.scene} ${dorMotion.scene}`;
  if (isOnda(id)) return `${journey.scene} ${ondaMotion.scene}`;
  if (isGala(id)) return `${journey.scene} ${galaMotion.scene}`;
  if (isPrism(id)) return `${journey.scene} ${prismMotion.scene}`;
  if (isRitm(id)) return `${journey.scene} ${ritmMotion.scene}`;
  if (isSuita(id)) return `${journey.scene} ${suitaMotion.scene}`;
  if (isScena(id)) return `${journey.scene} ${scenaMotion.scene}`;
  if (isCent(id)) return `${journey.scene} ${centMotion.scene}`;
  if (isAtlas(id)) return `${journey.scene} ${atlasMotion.scene}`;
  if (isSalon(id)) return `${journey.scene} ${salon.scene}`;
  if (isCeremony(id)) return `${journey.scene} ${ceremony.scene}`;
  if (isFantasy(id)) return `${journey.scene} ${fantasy.scene}`;
  return journey.scene;
}

// Measure the actual typeface and line breaks inside each piece of artwork.
// Transforms during the reveal must not affect these layout measurements.
function fitCoverText(box: HTMLElement) {
  // A grid's intrinsic height can exceed the printable strip even when
  // its children do not overflow the grid itself.
  const limit = box.dataset.part === "gilding" && box.parentElement
    ? box.parentElement.clientHeight * 0.145
    : Infinity;
  const overflows = () =>
    box.scrollHeight > Math.min(limit, box.clientHeight) + 1 ||
    box.scrollWidth > box.clientWidth + 1;
  box.style.removeProperty("font-size");
  box.removeAttribute("data-dense");
  if (!overflows()) return;

  let min = Number(box.dataset.fit);
  let max = Math.floor(parseFloat(getComputedStyle(box).fontSize));
  while (min < max) {
    const size = Math.ceil((min + max) / 2);
    box.style.fontSize = size + "px";
    if (overflows()) max = size - 1;
    else min = size;
  }
  box.style.fontSize = min + "px";
  if (overflows()) box.setAttribute("data-dense", "");
}

export function SceneCover({
  id,
  settings,
  titleId,
  buttonRef,
  open,
  skip,
  opening,
}: {
  id: Scene;
  settings: CinematicRevealSettings;
  titleId: string;
  buttonRef: Ref<HTMLButtonElement>;
  open: () => void;
  skip: () => void;
  opening: boolean;
}) {
  const { headline = "", recipientLabel, inscription, openLabel } = settings;
  const guest = recipientLabel.replace(/^Pentru /, "");
  const badge = headline.trim();
  const words = badge.split(/\s+/);
  const echo =
    words[0].length <= 4
      ? words[0]
      : words
          .filter((word) => !/^\d+$/.test(word))
          .slice(0, 3)
          .map((word) => Array.from(word)[0])
          .join("");
  const dedication = inscription || recipientLabel;
  const caption = inscription || "Invitație nominală";
  const original = hasSeparateBackdrop(id);
  const direction = sceneDirection(id);
  const [camera, , x, y] = direction;
  const move = opening && !original && id !== "solar" ? camera : undefined;
  const label = openLabel || scenes[id].action;
  const frame = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = frame.current;
    if (!element) return;
    const fit = () =>
      element.querySelectorAll<HTMLElement>("[data-fit]").forEach(fitCoverText);
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(element);
    document.fonts.addEventListener("loadingdone", fit);
    return () => {
      observer.disconnect();
      document.fonts.removeEventListener("loadingdone", fit);
    };
  }, [id, headline, guest, dedication, caption, label]);
  return (
    <div
      className={original ? `${s.stage} ${detail.original}` : s.stage}
      data-scene={id}
      data-print={invitationPrint(id)}
      data-collection={isCollectionScene(id) || undefined}
      data-artwork={original ? undefined : "object"}
      style={
        {
          "--hue": `${settings.hue ?? 0}deg`,
          ...(isOrizonturi(id) && {
            "--shade": scenes[id].background + "fa",
            background: scenes[id].background,
            fontFamily: orizonturiSans.has(id) ? "var(--font-inter), sans-serif" : undefined,
          }),
          "--cover": sceneImage(id, 0),
          "--inside": sceneImage(id, 1),
          "--backdrop": sceneImage(id, original ? 3 : 1),
        } as CSSProperties
      }
    >
      <div ref={frame} className={`${s.frame} ${copy.frame}`}>
        <div
          className={move ? `${s.inside} ${action.camera}` : s.inside}
          data-move={move}
          aria-hidden
          style={move ? { "--focus": `${x}% ${y}%` } as CSSProperties : undefined}
        >
          {id === "herbar" && (
            <>
              <div data-part="letter" className={s.letter}>
                <span data-fit="14">{headline}</span>
              </div>
              <div className={s.pocket} />
            </>
          )}
          {id === "luna" && (
            <>
              <div data-part="balloon" className={s.balloon} />
              <div className={s.pages} />
            </>
          )}
          {id === "prisma" && (
            <>
              <b className={s.echo}>{echo}</b>
              <div className={`${s.print} ${copy.print}`}>
                <div data-fit="13">
                  <b>{badge}</b>
                  <small>{caption}</small>
                </div>
                <strong data-fit="13">{guest}</strong>
              </div>
              <div className={s.refraction} />
              <div className={s.ray} />
            </>
          )}
          {opening && <SceneAction direction={direction} accent={scenes[id].foil} />}
        </div>
        <div className={s.closed} data-edition={isEdition(id) || undefined}>
          {!original && (
            <>
              {isEdition(id) ? (
                <div
                  className={motionClass(id)}
                  data-model={id}
                  data-opening={opening || undefined}
                  aria-hidden
                >
                  <i />
                  <i />
                </div>
              ) : (
                <div className={s.object} aria-hidden />
              )}
              {(id === "catifea" || id === "orbita" || id === "amalfi") && (
                <div className={s.second} aria-hidden />
              )}
              {id === "orbita" && <div className={s.core} aria-hidden />}
              <span
                data-fit="13"
                className={`${s.dedication} ${copy.dedication}`}
              >
                {dedication}
              </span>
            </>
          )}
          {id === "herbar" && (
            <>
              <span
                data-fit="13"
                className={`${s.recipient} ${copy.dedication}`}
              >
                {dedication}
              </span>
              <div className={s.flap} />
              <div data-part="seal" className={s.seal} />
            </>
          )}
          {id === "luna" && (
            <div className={s.book}>
              <div
                data-part="gilding"
                data-fit="14"
                data-long-title={badge.length > 13 || undefined}
                className={s.gilding}
              >
                <em>{inscription || "Povestea lui"}</em>
                <span>{headline}</span>
              </div>
            </div>
          )}
          {id === "prisma" && (
            <div data-part="badge" className={s.badge}>
              <div className={copy.identity} data-fit="14">
                <strong>{badge}</strong>
                <span>{caption}</span>
              </div>
              <b data-fit="14">{guest}</b>
              <i aria-hidden>{"////"}</i>
            </div>
          )}
        </div>
        {(id === "confetti" ||
          id === "timp" ||
          id === "catifea" ||
          id === "luna" ||
          id === "vinil" ||
          id === "cosmos" ||
          id === "disco") && (
          <div className={s.sparks} aria-hidden>
            {Array.from({ length: 14 }, (_, i) => (
              <i
                key={i}
                style={
                  {
                    "--i": i,
                    "--x": ((i * 37) % 85) + 7 + "%",
                    "--flight": ((i * 13) % 31) + 28 + "cqw",
                  } as CSSProperties
                }
              />
            ))}
          </div>
        )}
        <button
          id={titleId}
          className={s.touch}
          type="button"
          ref={buttonRef}
          onClick={open}
          disabled={opening}
        >
          <span className={copy.action} data-fit="15">
            {id === "luna" && (
              <svg
                viewBox="0 0 64 40"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden
              >
                <path d="M32 36Q19 27 2 34L10 17Q26 10 32 32Q38 10 54 17L62 34Q45 27 32 36ZM5 28Q19 21 32 34Q46 21 59 28M8 22Q22 17 32 33Q42 17 56 22M32 9V1M25 11L21 5M39 11L43 5" />
              </svg>
            )}
            {id === "prisma" && <ArrowUp strokeWidth={1.6} aria-hidden />}
            {label}
          </span>
        </button>
        <button className={s.skip} type="button" onClick={skip}>
          Sari peste introducere
        </button>
      </div>
    </div>
  );
}
