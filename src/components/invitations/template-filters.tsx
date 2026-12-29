"use client";

import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ArrowUp, Check, Search, SlidersHorizontal, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import {
  changeFilter,
  emptyFilters,
  type filterTemplates,
  type TemplateFilters,
} from "@/lib/invitations/template-filters";
import {
  coverColors,
  eventLabels,
  styleLabels,
  subcategories,
} from "@/lib/invitations/template-tags";
import { FavoriteFilter, type Choices } from "./template-choices";
import s from "./template-filters.module.css";

type Props = {
  filters: TemplateFilters;
  onChange: (filters: TemplateFilters) => void;
  results: ReturnType<typeof filterTemplates>;
  total: number;
  choices?: Choices;
  children?: ReactNode;
};

export function TemplateFilterBar({
  filters,
  onChange,
  results,
  total,
  choices,
  children,
}: Props) {
  const [expanded, setExpanded] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const panel = useId();
  const bar = useRef<HTMLDivElement>(null);
  const [away, setAway] = useState(false);
  useEffect(() => {
    if (!bar.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(([entry]) =>
      setAway(!entry.isIntersecting),
    );
    observer.observe(bar.current);
    return () => observer.disconnect();
  }, []);
  const { event, subcategory, style, color, query } = filters;
  const { items, events, subs, styles, colors } = results;
  const change = (key: keyof TemplateFilters, value: string) =>
    onChange(changeFilter(filters, key, value));
  const active = [
    ["subcategory", subcategory && subcategories[subcategory][1]],
    ["style", style && styleLabels[style]],
    ["color", color && coverColors[color][0]],
  ] as const;
  const count = active.filter(([, label]) => label).length;
  function reset() {
    choices?.setOnlyFavorites(false);
    onChange(emptyFilters);
    setExpanded(false);
  }
  function options(
    labels: Record<string, string>,
    counts: Map<string, number>,
  ) {
    return Object.entries(labels).map(([key, title]) => (
      <option key={key} value={key} disabled={!counts.get(key)}>
        {title} ({counts.get(key) ?? 0})
      </option>
    ));
  }
  return (
    <>
      <div
        ref={bar}
        tabIndex={-1}
        className={s.root}
        role="group"
        aria-label="Filtre pentru invitații"
      >
        {choices && <FavoriteFilter choices={choices} />}
        <div className={s.bar}>
          <div className={s.search}>
            <Search size={18} aria-hidden />
            <Input
              type="search"
              aria-label="Caută modele de invitații"
              placeholder="Caută…"
              value={query}
              onChange={(e) => change("query", e.target.value)}
            />
          </div>
          <Button
            ref={toggle}
            type="button"
            className={s.toggle}
            variant="outline"
            aria-expanded={expanded}
            aria-controls={panel}
            onClick={() => setExpanded(!expanded)}
          >
            <SlidersHorizontal size={17} aria-hidden /> Filtre
            {count ? " (" + count + ")" : ""}
          </Button>
          <label>
            Eveniment
            <Select
              aria-label="Tipul evenimentului"
              value={event}
              onChange={(e) => change("event", e.target.value)}
            >
              <option value="">Toate evenimentele</option>
              {options(eventLabels, events)}
            </Select>
          </label>
          {children}
        </div>
        <div id={panel} className={s.details} data-expanded={expanded}>
          <label>
            Subcategorie
            <Select
              aria-label="Subcategorie"
              value={subcategory}
              onChange={(e) => change("subcategory", e.target.value)}
            >
              <option value="">Toate subcategoriile</option>
              {Object.entries(eventLabels).map(([key, title]) => {
                if (event && event !== key) return null;
                const choices = Object.entries(subcategories)
                  .filter(([, [parent]]) => key === parent)
                  .map(([id, [, label]]) => (
                    <option key={id} value={id} disabled={!subs.get(id)}>
                      {label} ({subs.get(id) ?? 0})
                    </option>
                  ));
                return event ? (
                  choices
                ) : (
                  <optgroup key={key} label={title}>
                    {choices}
                  </optgroup>
                );
              })}
            </Select>
          </label>
          <label>
            Stil
            <Select
              aria-label="Stil"
              value={style}
              onChange={(e) => change("style", e.target.value)}
            >
              <option value="">Toate stilurile</option>
              {options(styleLabels, styles)}
            </Select>
          </label>
          <fieldset className={s.palette}>
            <legend>
              Culoarea copertei · {color ? coverColors[color][0] : "Toate"}
            </legend>
            <div>
              <button
                type="button"
                aria-label="Toate culorile"
                title="Toate culorile"
                aria-pressed={!color}
                onClick={() => change("color", "")}
              >
                <span className={s.allColors}>
                  {!color && <Check size={18} aria-hidden />}
                </span>
              </button>
              {Object.entries(coverColors).map(([id, [label, hex]]) => (
                <button
                  type="button"
                  key={id}
                  title={label + " (" + (colors.get(id) ?? 0) + ")"}
                  aria-label={label}
                  aria-pressed={id === color}
                  disabled={!colors.get(id) && id !== color}
                  onClick={() => change("color", id === color ? "" : id)}
                >
                  <span style={{ backgroundColor: hex }}>
                    {id === color && <Check size={18} aria-hidden />}
                  </span>
                </button>
              ))}
            </div>
          </fieldset>
          <Button
            type="button"
            className={s.done}
            onClick={() => {
              setExpanded(false);
              toggle.current?.focus();
            }}
          >
            Vezi rezultatele ({items.length})
          </Button>
        </div>
        {!expanded && count > 0 && (
          <div className={s.chips}>
            {active.map(
              ([key, label]) =>
                label && (
                  <button
                    type="button"
                    key={key}
                    aria-label={"Elimină " + label}
                    onClick={() => change(key, "")}
                  >
                    {label}
                    <X size={15} aria-hidden />
                  </button>
                ),
            )}
          </div>
        )}
        <div className={s.summary}>
          <span role="status">
            {items.length} din {total} de modele
          </span>
          {(event || count > 0 || query || choices?.included) && (
            <button type="button" onClick={reset}>
              Resetează
            </button>
          )}
        </div>
        {!items.length && (
          <div className={s.empty}>
            {choices?.included?.size === 0
              ? "Apasă pe inimă pentru a salva primul model."
              : "Nu am găsit niciun model."}
            <Button type="button" variant="secondary" onClick={reset}>
              Arată toate modelele
            </Button>
          </div>
        )}
      </div>
      {away && (
        <div className={s.back}>
          <Button
            type="button"
            aria-label="Înapoi la filtre"
            onClick={() => {
              bar.current?.scrollIntoView({ block: "start" });
              bar.current?.focus({ preventScroll: true });
            }}
          >
            <ArrowUp size={16} aria-hidden /> Filtre
          </Button>
        </div>
      )}
    </>
  );
}
