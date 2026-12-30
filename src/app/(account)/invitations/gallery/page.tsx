"use client";
import { Suspense, useState, useMemo, useRef, useEffect, memo } from "react";
import Link from "next/link";
import Image from "next/image";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, Mail, Images, RotateCcw } from "lucide-react";
import { WorkspaceProvider, useWorkspace } from "@/lib/api/workspace-context";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/input";
import { TemplateFilterBar } from "@/components/invitations/template-filters";
import { Envelope } from "@/components/invitations/stationery";
import { TemplateComparison } from "@/components/invitations/template-comparison";
import {
  FavoriteButton,
  TemplateCard,
  ComparisonTray,
  SyncNotice,
} from "@/components/invitations/template-choices";
import { useAccountChoices } from "@/components/invitations/use-account-choices";
import { CinematicReveal } from "@/components/invitations/cinematic-reveal";
import { ReplyDialog } from "@/components/invitations/reply-sheet";
import { InvitationRenderer } from "@/components/invitations/invitation-renderer";
import { invitationExperienceFromResource } from "@/components/invitations/invitation-experience";
import {
  applyInvitationTemplate,
  createInitialSnapshot,
  serializeSnapshot,
  invitationTemplates,
  text,
} from "@/lib/invitations/editor-model";
import { isScene, sceneHue } from "@/lib/invitations/scenes";
import {
  readOpening,
  chooseOpening,
  type Opening,
} from "@/lib/invitations/opening";
import { createTemplateSearch } from "@/lib/invitations/template-search";
import {
  filterTemplates,
  readTemplateFilters,
} from "@/lib/invitations/template-filters";
import type { Template } from "@/lib/invitations/template-choices";
import s from "./gallery.module.css";

const search = createTemplateSearch([...invitationTemplates].reverse());
const modes = {
  model: "Animația modelului",
  matched: "Plic asortat",
  panels: "Două panouri",
  direct: "Direct în invitație",
};

function example(template: Template, mode: Opening) {
  const copy = applyInvitationTemplate(
    createInitialSnapshot(),
    template.design,
  );
  return {
    ...copy,
    experience: { ...copy.experience, ...chooseOpening(mode) },
  };
}

const Artwork = memo(function Artwork({
  template,
  envelope,
}: {
  template: Template;
  envelope: boolean;
}) {
  const frame = useRef<HTMLSpanElement>(null);
  const [near, setNear] = useState(false);
  useEffect(() => {
    const el = frame.current;
    if (!el || !envelope) return;
    const observer = new IntersectionObserver(
      ([entry]) => setNear(entry.isIntersecting),
      { rootMargin: "350px" },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [envelope]);
  if (envelope) {
    const { sections, experience } = example(template, "matched");
    const hero = sections.find((section) => section.type === "hero")?.content;
    return (
      <span
        className={s.envelope}
        ref={frame}
        style={{ backgroundColor: experience.panelColor }}
      >
        {near && (
          <Envelope
            paper={{
              ...experience,
              template: template.id,
              hue: sceneHue(hero?.sceneHue),
            }}
            name={text(hero?.names)}
          />
        )}
      </span>
    );
  }
  const { id, design } = template;
  return isScene(id) || id === "nocturne" ? (
    <Image
      className={s.cover}
      loading="lazy"
      src={
        "/invitation-art/" +
        (id === "nocturne" ? "nocturne-glass" : id + "-0") +
        ".webp"
      }
      alt=""
      unoptimized
      width={360}
      height={480}
    />
  ) : (
    <span
      className={s.cover}
      style={{ background: design.background, color: design.accent }}
    >
      A & M
    </span>
  );
});

export default function Page() {
  return (
    <WorkspaceProvider allowNoWorkspace>
      <Suspense fallback={null}>
        <Gallery />
      </Suspense>
    </WorkspaceProvider>
  );
}

function Gallery() {
  const { user, loading, loadError, currentWorkspace, demoMode, refresh } =
    useWorkspace();
  const params = useSearchParams();
  const choices = useAccountChoices(!loading, params.get("favorite") === "1");
  const [filters, setFilters] = useState(() =>
    readTemplateFilters(new URLSearchParams(params)),
  );
  const [mode, setMode] = useState<Opening>(
    () => readOpening(params.get("opening")) ?? "model",
  );
  const [replyOpen, setReplyOpen] = useState(false);
  const [preview, setPreview] = useState<Template>();
  const [replay, setReplay] = useState(0);
  const { included } = choices;
  const results = useMemo(() => {
    const ranked = search(filters.query);
    return filterTemplates(
      included ? ranked.filter((t) => included.has(t.id)) : ranked,
      filters,
    );
  }, [filters, included]);
  const snapshot = useMemo(
    () => (preview ? example(preview, mode) : null),
    [preview, mode],
  );
  const canEdit =
    demoMode || currentWorkspace?.capabilities.includes("invitation.write");
  const back = currentWorkspace ? "/invitations" : "/start";
  if (loadError)
    return (
      <main className="p-6">
        Galeria nu s-a putut încărca.{" "}
        <Button onClick={() => void refresh()}>Reîncearcă</Button>
      </main>
    );
  if (loading || !user)
    return (
      <div role="status" className="p-6">
        Se încarcă galeria…
      </div>
    );
  const envelopes = mode === "matched";
  function open(template: Template, opening: Opening) {
    setMode(opening);
    setPreview(template);
  }
  return (
    <main className="mx-auto max-w-6xl px-4 py-4 pb-10 text-ink sm:px-7">
      {choices.comparing ? (
        <TemplateComparison
          choices={choices}
          initialMode={mode}
          onPreview={open}
        />
      ) : (
        <>
          <Link
            href={back}
            className="inline-flex min-h-11 items-center gap-2 text-sm text-brand"
          >
            <ArrowLeft size={16} aria-hidden />
            {currentWorkspace ? "Invitații" : "Contul meu"}
          </Link>
          <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
            <h1 className="font-brand text-3xl font-semibold">
              Galeria de invitații
            </h1>
            <Button onClick={() => setMode(envelopes ? "model" : "matched")}>
              {envelopes ? (
                <Images size={17} aria-hidden />
              ) : (
                <Mail size={17} aria-hidden />
              )}
              {envelopes ? "Vezi coperțile" : "Vezi plicurile"}
            </Button>
          </div>
          <TemplateFilterBar
            filters={filters}
            choices={choices}
            onChange={setFilters}
            results={results}
            total={invitationTemplates.length}
          >
            <label>
              Deschidere
              <Select
                aria-label="Deschidere"
                value={mode}
                onChange={(e) =>
                  setMode(readOpening(e.target.value) ?? "model")
                }
              >
                {Object.entries(modes).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </Select>
            </label>
          </TemplateFilterBar>
          <div className={s.grid} aria-label="Modele de invitații">
            {results.items.map((template) => (
              <TemplateCard
                key={template.id}
                template={template}
                choices={choices}
              >
                <button
                  className={s.tile}
                  type="button"
                  onClick={() => open(template, mode)}
                >
                  <Artwork template={template} envelope={envelopes} />
                  <span className="mt-2 text-sm font-semibold">
                    {template.name}
                  </span>
                  <span className="mt-1 text-xs text-muted">
                    {template.description}
                  </span>
                </button>
              </TemplateCard>
            ))}
          </div>
          <ComparisonTray choices={choices} />
        </>
      )}
      <Modal
        open={!!preview}
        title={preview?.name}
        onClose={() => replyOpen ? setReplyOpen(false) : setPreview(undefined)}
        size="sm"
      >
        {preview && snapshot && (
          <>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <FavoriteButton choices={choices} template={preview} />
              <Button
                variant="outline"
                aria-label="Reia animația"
                onClick={() => setReplay((n) => n + 1)}
              >
                <RotateCcw size={16} aria-hidden />
              </Button>
              {canEdit && (
                <Link
                  className="inline-flex min-h-11 items-center text-sm font-semibold text-brand"
                  href={"/invitations/editor?model=" + preview.id}
                >
                  Vezi în editor
                </Link>
              )}
            </div>
            <SyncNotice choices={choices} />
            <CinematicReveal
              key={replay}
              variant="embedded"
              autoRevealDelayMs={null}
              focusOnOpen={false}
              showReplay={false}
              settings={invitationExperienceFromResource(
                serializeSnapshot(snapshot),
                "Andreea",
              )}
            >
              {replyOpen && <ReplyDialog snapshot={snapshot} onClose={() => setReplyOpen(false)} />}
              <InvitationRenderer
                onRsvp={() => setReplyOpen(true)}
                snapshot={snapshot}
                resolveMedia={(_, url) => url || ""}
              />
            </CinematicReveal>
          </>
        )}
      </Modal>
    </main>
  );
}
