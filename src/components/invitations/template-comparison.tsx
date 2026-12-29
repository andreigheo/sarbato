"use client";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, Maximize2, Minimize2, Play, RotateCcw } from "lucide-react";
import {
  applyInvitationTemplate,
  createInitialSnapshot,
  type InvitationEditorSnapshot,
} from "@/lib/invitations/editor-model";
import { chooseOpening, type Opening } from "@/lib/invitations/opening";
import type { Template } from "@/lib/invitations/template-choices";
import { CinematicReveal } from "./cinematic-reveal";
import {
  InvitationRenderer,
  type InvitationMediaResolver,
} from "./invitation-renderer";
import { invitationExperienceFromResource } from "./invitation-experience";
import { FavoriteButton, SyncNotice, type Choices } from "./template-choices";
import s from "./template-choices.module.css";

const modes = {
  model: "Animații",
  matched: "Plicuri",
  panels: "Panouri",
  direct: "Direct",
} as const;
const demoMedia: InvitationMediaResolver = (_, url) => url || "";

type Props = {
  choices: Choices;
  snapshot?: InvitationEditorSnapshot;
  initialMode?: Opening;
  resolveMedia?: InvitationMediaResolver;
  onApply?: (snapshot: InvitationEditorSnapshot) => void;
  onPreview?: (template: Template, mode: Opening) => void;
  href?: (template: Template, mode: Opening) => string;
};

function Frame({
  preview,
  resolveMedia,
  playing,
  replay,
}: {
  preview: InvitationEditorSnapshot;
  resolveMedia: InvitationMediaResolver;
  playing: boolean;
  replay: number;
}) {
  const frame = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = frame.current!;
    const resize = () =>
      el.style.setProperty(
        "--scale",
        String(el.getBoundingClientRect().width / 360),
      );
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  const { experience, design, sections } = preview;
  const settings = invitationExperienceFromResource(
    {
      settings: { experience, template: design.template },
      document: { sections },
    },
    "Andreea",
  );
  const url = resolveMedia(
    experience.coverMediaId ?? "",
    experience.coverImageUrl ?? "",
  );
  if (url) settings.coverImageUrl = url;
  // The comparison ends at the cover. Keep guest actions and section anchors
  // isolated from the editor and from the other candidate.
  const hero = sections.find((section) => section.type === "hero");
  const cover = {
    ...preview,
    sections: hero
      ? [{ ...hero, visible: true, id: "comparison-" + design.template }]
      : [],
  };
  return (
    <div
      ref={frame}
      className={s.frame}
      style={{ background: design.background }}
    >
      <div className={s.canvas}>
        <CinematicReveal
          key={replay}
          settings={settings}
          variant="embedded"
          focusOnOpen={false}
          showReplay={false}
          autoRevealDelayMs={playing ? 180 : null}
        >
          <div inert>
            <InvitationRenderer
              snapshot={cover}
              resolveMedia={resolveMedia}
              editorDevice="mobile"
            />
          </div>
        </CinematicReveal>
      </div>
    </div>
  );
}

export function TemplateComparison({
  choices,
  snapshot,
  initialMode = "model",
  resolveMedia = demoMedia,
  onApply,
  href,
  onPreview,
}: Props) {
  const [mode, setMode] = useState(initialMode);
  const [replay, setReplay] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [large, setLarge] = useState<string>();
  const back = useRef<HTMLButtonElement>(null);
  const base = useMemo(() => snapshot ?? createInitialSnapshot(), [snapshot]);
  useLayoutEffect(() => {
    back.current?.focus({ preventScroll: true });
    back.current?.scrollIntoView({ block: "start" });
  }, []);
  useEffect(() => {
    if (onApply) return;
    function escape(e: KeyboardEvent) {
      if (e.key === "Escape" && !document.querySelector('[role="dialog"]'))
        choices.back();
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [onApply, choices]);
  function restart(play: boolean) {
    setPlaying(play);
    setReplay((index) => index + 1);
  }
  return (
    <div
      className={s.comparison}
      role="group"
      aria-label="Comparație între modele"
    >
      <button
        type="button"
        className={s.back}
        ref={back}
        onClick={choices.back}
      >
        <ArrowLeft size={17} aria-hidden />
        Înapoi la modele
      </button>
      <SyncNotice choices={choices} />
      <div className={s.modes} role="group" aria-label="Deschidere">
        {Object.entries(modes).map(([id, label]) => (
          <button
            type="button"
            key={id}
            aria-pressed={mode === id}
            onClick={() => {
              setMode(id as Opening);
              restart(false);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div className={s.controls}>
        {mode !== "direct" ? (
          <>
            <button
              type="button"
              className={s.primary}
              onClick={() => restart(true)}
            >
              <Play size={16} aria-hidden />
              {large ? "Redă" : "Redă ambele"}
            </button>
            <button
              type="button"
              aria-label="Reia de la început"
              onClick={() => restart(false)}
            >
              <RotateCcw size={16} aria-hidden />
              Reia
            </button>
          </>
        ) : (
          <span>Coperta apare fără animație.</span>
        )}
      </div>
      <div className={s.panes} data-large={!!large}>
        {choices.pair.map((template) => {
          const next = applyInvitationTemplate(base, template.design);
          const preview = {
            ...next,
            experience: { ...next.experience, ...chooseOpening(mode) },
          };
          const zoom = large === template.id;
          return (
            <div key={template.id} hidden={!!large && !zoom} className={s.pane}>
              <div className={s.name}>
                <span>{template.name}</span>
                <FavoriteButton choices={choices} template={template} />
              </div>
              <Frame
                preview={preview}
                resolveMedia={resolveMedia}
                playing={playing}
                replay={replay}
              />
              <button
                type="button"
                className={s.zoom}
                aria-label={
                  (zoom ? "Vezi ambele" : "Mărește") + " · " + template.name
                }
                onClick={() => setLarge(zoom ? undefined : template.id)}
              >
                {zoom ? (
                  <Minimize2 size={15} aria-hidden />
                ) : (
                  <Maximize2 size={15} aria-hidden />
                )}
                {zoom ? "Vezi ambele" : "Mărește"}
              </button>
              {onApply ? (
                <button
                  type="button"
                  className={s.primary}
                  aria-label={"Aplică · " + template.name}
                  onClick={() => onApply(preview)}
                >
                  Aplică
                </button>
              ) : onPreview ? (
                <button
                  type="button"
                  className={s.primary}
                  onClick={() => onPreview(template, mode)}
                >
                  Vezi invitația
                </button>
              ) : (
                <a className={s.primary} href={href?.(template, mode)}>
                  Vezi invitația
                </a>
              )}
            </div>
          );
        })}
      </div>
      {onApply && (
        <div className={s.hint}>
          Se aplică modelul și deschiderea selectată.
        </div>
      )}
    </div>
  );
}
