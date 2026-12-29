"use client";

import { artDirection } from "@/lib/invitations/atelier";
import { textureNames, readTexture } from "@/lib/invitations/stock";
import { chooseOpening } from "@/lib/invitations/opening";
import * as React from "react";
import {
  Aperture,
  Columns2,
  Eye,
  Gauge,
  ImagePlus,
  MailOpen,
  PlayCircle,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Button, Field, Input, Select } from "@/components/ui";
import type { InvitationExperienceSettings } from "@/lib/invitations/editor-model";
import { isScene, scenes, sceneImage } from "@/lib/invitations/scenes";
import { invitationSealOptions } from "@/lib/invitations/seals";

import { Envelope, invitationInitials } from "./stationery";
import { WaxSeal } from "./wax-seal";

export function InvitationExperiencePanel({
  template,
  headline,
  hue,
  experience,
  onChange,
  uploading,
  onUploadCover,
  coverPreviewUrl,
  onPreviewReveal,
  coverFields,
}: {
  template?: string;
  headline?: string;
  hue?: number;
  experience: InvitationExperienceSettings;
  onChange: (update: Partial<InvitationExperienceSettings>) => void;
  uploading: boolean;
  onUploadCover: (file: File) => void;
  coverPreviewUrl?: string;
  onPreviewReveal?: () => void;
  coverFields?: React.ReactNode;
}) {
  const scene = isScene(template) ? template : null;
  const selected =
    experience.opening ??
    (!experience.enabled
      ? "direct"
      : experience.style === "split_panels"
        ? "panels"
        : scene
          ? "model"
          : "matched");
  const illustrated = selected === "model";
  const coverInputRef = React.useRef<HTMLInputElement>(null);

  const safeCoverPreviewUrl = safePreviewUrl(
    coverPreviewUrl || experience.coverImageUrl,
  );
  return (
    <div className="space-y-5 p-4">
      <div>
        <p className="text-sm font-semibold text-ink">
          Cum se deschide invitația
        </p>
        <p className="mt-1 text-xs leading-relaxed text-muted">
          Alege ce vede invitatul înainte să apară invitația. Alegerea se
          păstrează și când schimbi modelul.
        </p>
        {onPreviewReveal ? (
          <Button
            className="mt-3 w-full"
            variant="outline"
            size="sm"
            onClick={onPreviewReveal}
          >
            <PlayCircle className="size-3.5" aria-hidden />
            Vezi deschiderea
          </Button>
        ) : null}
      </div>

      <fieldset className="space-y-2">
        <legend className="text-xs font-semibold text-ink">
          Alege animația de început
        </legend>
        <div className="grid grid-cols-2 gap-2">
          <ExperienceStyleButton
            active={selected === "model"}
            icon={<Sparkles className="size-4" aria-hidden />}
            title="Animația modelului"
            description={scene ? scenes[scene].action : "Cartonaș cu monogramă"}
            onClick={() => onChange(chooseOpening("model"))}
          />
          <ExperienceStyleButton
            active={selected === "matched"}
            icon={<MailOpen className="size-4" aria-hidden />}
            title="Plic asortat"
            description="Hârtie și sigiliu în culorile modelului"
            onClick={() => onChange(chooseOpening("matched"))}
          />
          <ExperienceStyleButton
            active={selected === "panels"}
            icon={<Columns2 className="size-4" aria-hidden />}
            title="Două panouri"
            description="Se deschid lateral"
            onClick={() => onChange(chooseOpening("panels"))}
          />
          <ExperienceStyleButton
            active={selected === "direct"}
            icon={<Eye className="size-4" aria-hidden />}
            title="Direct în invitație"
            description="Fără introducere"
            onClick={() => onChange(chooseOpening("direct"))}
          />
        </div>
      </fieldset>

      {experience.enabled ? (
        <>
          {illustrated && scene ? (
            <div>
              <div
                className="aspect-[3/2] rounded-xl bg-cover bg-center"
                aria-hidden
                style={{ backgroundImage: sceneImage(scene, "preview") }}
              />
              {coverFields}
            </div>
          ) : (
            <>
              <div
                className="relative isolate h-44 overflow-hidden rounded-xl bg-subtle"
                style={{
                  backgroundColor: experience.panelColor,
                }}
                aria-label="Previzualizarea animației de început"
              >
                <div className="absolute inset-0 grid place-items-center text-center">
                  <div className="w-full max-w-56">
                    <Envelope
                      name={headline || experience.frontMessage || ""}
                      paper={{
                        ...experience,
                        opening: selected,
                        template,
                        hue,
                        coverImageUrl: safeCoverPreviewUrl,
                      }}
                    />
                  </div>
                </div>
              </div>

              <Field label="Textură">
                <Select
                  value={experience.texture}
                  onChange={(event) => onChange({ texture: readTexture(event.target.value) })}
                >
                  {Object.entries(textureNames).map(([key, label]) => (
                    <option key={key} value={key}>
                      {key === "paper" ? `${label} · ${textureNames[artDirection(template).material]}` : label}
                    </option>
                  ))}
                </Select>
              </Field>

              {selected === "matched" ? (
                <fieldset className="space-y-2">
                  <legend className="text-xs font-semibold text-ink">
                    Sigiliul plicului
                  </legend>
                  <p className="text-xs leading-relaxed text-muted">
                    Alege matrița de ceară. Culoarea sigiliului se aplică
                    tuturor variantelor.
                  </p>
                  <div className="grid grid-cols-2 gap-2">
                    {invitationSealOptions.map((option) => {
                      const active = experience.sealStyle === option.id;
                      return (
                        <button
                          key={option.id}
                          type="button"
                          aria-pressed={active}
                          onClick={() => onChange({ sealStyle: option.id })}
                          className={`min-h-24 rounded-xl border p-3 text-left outline-none transition-[border-color,background-color,box-shadow] focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 ${
                            active
                              ? "border-brand bg-brand-softer shadow-sm"
                              : "border-line bg-surface hover:border-brand/45 hover:bg-subtle"
                          }`}
                        >
                          <span className="flex flex-wrap items-center gap-1.5">
                            <span className="size-11 shrink-0">
                              <WaxSeal
                                sealStyle={option.id}
                                monogram={
                                  experience.monogram ||
                                  invitationInitials(
                                    headline || experience.frontMessage || "",
                                  )
                                }
                                color={experience.accentColor}
                              />
                            </span>
                            <span className="text-sm font-semibold text-ink">
                              {option.label}
                            </span>
                          </span>
                          <span className="mt-2 block text-[11px] leading-snug text-muted">
                            {option.description}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </fieldset>
              ) : null}

              <div className="flex gap-2">
                <Button
                  className="flex-1"
                  variant="outline"
                  size="sm"
                  loading={uploading}
                  disabled={uploading}
                  onClick={() => coverInputRef.current?.click()}
                >
                  <ImagePlus className="size-4" aria-hidden />
                  {experience.coverImageUrl || experience.coverMediaId
                    ? "Înlocuiește coperta"
                    : "Adaugă copertă"}
                </Button>
                {experience.coverImageUrl || experience.coverMediaId ? (
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    onClick={() =>
                      onChange({ coverImageUrl: null, coverMediaId: null })
                    }
                    aria-label="Elimină imaginea de copertă"
                  >
                    <Trash2 className="size-4 text-danger" aria-hidden />
                  </Button>
                ) : null}
                <input
                  ref={coverInputRef}
                  className="hidden"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) onUploadCover(file);
                    event.currentTarget.value = "";
                  }}
                />
              </div>
              <Field label="Link extern pentru copertă (opțional)">
                <Input
                  type="url"
                  value={experience.coverImageUrl ?? ""}
                  placeholder="https://…"
                  onChange={(event) =>
                    onChange({
                      coverImageUrl: event.target.value || null,
                      ...(event.target.value ? { coverMediaId: null } : {}),
                    })
                  }
                />
              </Field>

              <div className="grid grid-cols-2 gap-3">
                <ExperienceColor
                  label={selected === "panels" ? "Panouri" : "Hârtie"}
                  value={experience.panelColor}
                  onChange={(panelColor) => onChange({ panelColor })}
                />
                <ExperienceColor
                  label={selected === "matched" ? "Sigiliu" : "Accent"}
                  value={experience.accentColor}
                  onChange={(accentColor) => onChange({ accentColor })}
                />
              </div>
              <ExperienceColor
                label="Fundalul revelației"
                value={experience.backgroundColor}
                onChange={(backgroundColor) => onChange({ backgroundColor })}
              />

              <div className="grid grid-cols-2 gap-3">
                <Field label="Monogramă">
                  <Input
                    value={experience.monogram ?? ""}
                    maxLength={12}
                    placeholder="Inițiale"
                    onChange={(event) =>
                      onChange({ monogram: event.target.value || null })
                    }
                  />
                </Field>
                <Field label="Text frontal">
                  <Input
                    value={experience.frontMessage ?? ""}
                    maxLength={160}
                    placeholder="O invitație pentru voi"
                    onChange={(event) =>
                      onChange({ frontMessage: event.target.value || null })
                    }
                  />
                </Field>
              </div>

            </>
          )}
          <Field label={`Durată ${(experience.durationMs / 1000).toFixed(1)}s`}>
            <input
              className="min-h-11 w-full accent-[var(--brand)]"
              type="range"
              min="900"
              max="3000"
              step="100"
              value={experience.durationMs}
              onChange={(event) =>
                onChange({ durationMs: Number(event.target.value) })
              }
            />
          </Field>

          <div className="space-y-2 rounded-xl bg-subtle/70 p-3 text-xs text-muted">
            <p className="flex gap-2">
              <Eye
                className="mt-0.5 size-3.5 shrink-0 text-brand"
                aria-hidden
              />
              Animația rulează la prima deschidere. La revenirile următoare,
              invitatul intră direct în invitație.
            </p>
            <p className="flex gap-2">
              <Gauge
                className="mt-0.5 size-3.5 shrink-0 text-success"
                aria-hidden
              />
              Cu mișcarea redusă, conținutul apare imediat, fără tranziții care
              blochează accesul.
            </p>
            <p className="flex gap-2">
              <Sparkles
                className="mt-0.5 size-3.5 shrink-0 text-accent"
                aria-hidden
              />
              Mișcarea folosește doar transformări accelerate și nu pornește
              audio.
            </p>
          </div>
        </>
      ) : (
        <div className="rounded-xl bg-subtle/70 p-4">
          <p className="text-sm font-semibold text-ink">
            Invitația se deschide direct
          </p>
          <p className="mt-1 text-xs leading-relaxed text-muted">
            Invitatul ajunge imediat la copertă și la conținut. Poți reveni
            oricând aici dacă vrei să adaugi un plic sau două panouri.
          </p>
        </div>
      )}
    </div>
  );
}

function ExperienceStyleButton({
  active,
  icon,
  title,
  description,
  onClick,
}: {
  active: boolean;
  icon: React.ReactNode;
  title: string;
  description: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`min-w-0 [overflow-wrap:anywhere] min-h-20 rounded-xl p-3 text-left outline-none transition-[background-color,color,box-shadow] focus-visible:ring-2 focus-visible:ring-brand focus-visible:ring-offset-2 ${
        active
          ? "bg-action text-on-action shadow-sm"
          : "bg-subtle text-ink hover:bg-brand-softer"
      }`}
    >
      <span className="flex flex-wrap items-center gap-2 text-sm font-semibold">
        {icon}
        {title}
      </span>
      <span
        className={`mt-1 block text-xs ${active ? "text-white/75" : "text-muted"}`}
      >
        {description}
      </span>
    </button>
  );
}

function safePreviewUrl(value: string | null) {
  if (!value) return "";
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  try {
    const url = new URL(value);
    return url.protocol === "https:" ||
      url.protocol === "http:" ||
      url.protocol === "blob:"
      ? value
      : "";
  } catch {
    return "";
  }
}

function ExperienceColor({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <Field label={label}>
      <div className="flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-2">
        <label
          className="relative size-8 shrink-0 cursor-pointer overflow-hidden rounded-md border border-line"
          style={{ backgroundColor: value }}
        >
          <input
            className="absolute inset-0 size-full cursor-pointer opacity-0"
            type="color"
            value={/^#[0-9a-f]{6}$/i.test(value) ? value : "#3B183F"}
            onChange={(event) => onChange(event.target.value)}
            aria-label={label}
          />
        </label>
        <input
          key={value}
          className="min-h-11 min-w-0 flex-1 bg-transparent font-mono text-xs uppercase text-ink outline-none"
          defaultValue={value.toUpperCase()}
          pattern="#[0-9A-Fa-f]{6}"
          title="Folosește formatul #RRGGBB, de exemplu #3B183F"
          onBlur={(event) => {
            const candidate = event.currentTarget.value.trim();
            if (/^#[0-9a-f]{6}$/i.test(candidate)) {
              const normalized = candidate.toUpperCase();
              event.currentTarget.value = normalized;
              onChange(normalized);
            } else {
              event.currentTarget.value = value.toUpperCase();
            }
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
            if (event.key === "Escape") {
              event.currentTarget.value = value.toUpperCase();
              event.currentTarget.blur();
            }
          }}
          aria-label={`${label} în format HEX`}
        />
        <Aperture className="size-3.5 text-faint" aria-hidden />
      </div>
    </Field>
  );
}
