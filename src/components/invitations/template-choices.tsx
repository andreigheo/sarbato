"use client";

import {
  useCallback,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import { Check, Columns2, Heart, X } from "lucide-react";
import {
  chosenTemplates,
  readChoices,
  toggleChoice,
  type Template,
  type TemplateId,
} from "@/lib/invitations/template-choices";
import s from "./template-choices.module.css";

const favoritesStorageName = "sarbato.invitation.favorites.v1";
const comparisonStorageName = "sarbato.invitation.comparison.v1";
const change = "sarbato:invitation-choices";
const empty = () => null;
function subscribe(refresh: () => void) {
  window.addEventListener(change, refresh);
  window.addEventListener("storage", refresh);
  window.addEventListener("pageshow", refresh);
  return () => {
    window.removeEventListener(change, refresh);
    window.removeEventListener("storage", refresh);
    window.removeEventListener("pageshow", refresh);
  };
}

// Only catalog IDs leave React state. A blocked or full browser store should
// still allow shortlisting and comparison until the page is closed.
function useStoredIds(key: string) {
  const store = useCallback(
    () => (key === favoritesStorageName ? window.localStorage : window.sessionStorage),
    [key],
  );
  const [temporary, setTemporary] = useState<TemplateId[]>();
  const read = useCallback(() => {
    try {
      return store().getItem(key) ?? "[]";
    } catch {
      return null;
    }
  }, [key, store]);
  const raw = useSyncExternalStore(subscribe, read, empty);
  const ids = useMemo(
    () => temporary ?? readChoices(raw, key === favoritesStorageName ? undefined : 2),
    [temporary, raw, key],
  );
  function toggle(id: TemplateId) {
    const next = toggleChoice(ids, id);
    try {
      store().setItem(key, JSON.stringify(next));
      setTemporary(undefined);
      window.dispatchEvent(new Event(change));
    } catch {
      setTemporary(next);
    }
  }
  return { ids, toggle, temporary: !!temporary || raw === null };
}

type Account = {
  userId: string;
  ids: TemplateId[];
  ready: boolean;
  saving: boolean;
  error: string;
  toggle: (id: TemplateId) => void;
  save: (ids: TemplateId[], favorite: boolean) => Promise<boolean>;
  refresh: () => void;
};
export function useTemplateChoices(
  initialFavorites = false,
  account?: Account,
) {
  const local = useStoredIds(favoritesStorageName);
  const favorites = account ?? local;
  const pair = useStoredIds(account ? comparisonStorageName + "." + account.userId : comparisonStorageName);
  const [onlyFavorites, setOnlyFavorites] = useState(initialFavorites);
  const [comparing, setComparing] = useState(false);
  const [full, setFull] = useState(false);
  const tray = useRef<HTMLDivElement>(null);
  const bindTray = useCallback((element: HTMLDivElement | null) => {
    tray.current = element;
  }, []);
  function scrollContainer() {
    const node = tray.current;
    return node?.closest('[role="dialog"]')
      ? node.parentElement
      : document.scrollingElement;
  }
  const scroll = useRef(0);
  const included = useMemo(
    () => (onlyFavorites ? new Set(favorites.ids) : null),
    [onlyFavorites, favorites.ids],
  );
  function togglePair(id: TemplateId) {
    if (pair.ids.length === 2 && !pair.ids.includes(id)) {
      setFull(true);
      return;
    }
    setFull(false);
    pair.toggle(id);
  }
  function compare() {
    scroll.current = scrollContainer()?.scrollTop ?? 0;
    setFull(false);
    setComparing(true);
  }
  function back() {
    setComparing(false);
    requestAnimationFrame(() => {
      if (!tray.current) return;
      const container = scrollContainer();
      if (container) container.scrollTop = scroll.current;
      tray.current.focus({ preventScroll: true });
    });
  }
  return {
    favorites,
    local,
    account,
    included,
    setOnlyFavorites,
    pair: chosenTemplates(pair.ids),
    togglePair,
    full,
    comparing: comparing && pair.ids.length === 2,
    compare,
    back,
    bindTray,
  };
}
export type Choices = ReturnType<typeof useTemplateChoices>;

export function FavoriteFilter({ choices: c }: { choices: Choices }) {
  return (
    <>
      <div className={s.filter}>
        <button
          type="button"
          aria-pressed={!!c.included}
          onClick={() => c.setOnlyFavorites(!c.included)}
        >
          <Heart
            size={16}
            fill={c.included ? "currentColor" : "none"}
            aria-hidden
          />{" "}
          Favorite ({c.favorites.ids.length})
        </button>
        <span>
          {c.account
            ? c.account.error
              ? "Sincronizare întreruptă"
              : !c.account.ready
                ? "Se încarcă…"
                : c.account.saving
                  ? "Se salvează…"
                  : "Salvate în cont"
            : c.local.temporary
              ? "Salvarea e disponibilă doar pe această pagină."
              : "Salvate în acest browser"}
        </span>
      </div>
      <SyncNotice choices={c} />
      <FavoriteTransfer choices={c} />
    </>
  );
}

export function SyncNotice({ choices: { account } }: { choices: Choices }) {
  return account?.error ? (
    <div className={s.notice} role="alert">
      {account.error}{" "}
      <button type="button" onClick={account.refresh}>
        Actualizează
      </button>
    </div>
  ) : null;
}

function FavoriteTransfer({
  choices: { account, local },
}: {
  choices: Choices;
}) {
  const [message, setMessage] = useState("");
  if (!account) {
    return local.ids.length ? (
      <a
        className={s.transfer}
        download="sarbato-favorite.json"
        href={
          "data:application/json;charset=utf-8," +
          encodeURIComponent(JSON.stringify(local.ids))
        }
      >
        Descarcă favoritele pentru import în cont
      </a>
    ) : null;
  }
  async function importIds(ids: TemplateId[]) {
    if (!account) return;
    const pending = ids.filter((id) => !account.ids.includes(id));
    if (!ids.length) {
      setMessage("Fișierul nu conține modele valide.");
      return;
    }
    if (!pending.length) {
      setMessage("Toate modelele sunt deja în cont.");
      return;
    }
    setMessage("");
    if (await account.save(pending, true))
      setMessage("Modele adăugate în cont: " + pending.length + ".");
  }
  const missing = local.ids.filter((id) => !account.ids.includes(id));
  return (
    <details className={s.transfer}>
      <summary>
        {missing.length
          ? "Importă favoritele din browser (" + missing.length + ")"
          : "Importă favorite"}
      </summary>
      {missing.length > 0 && (
        <button
          type="button"
          disabled={!account.ready || account.saving}
          onClick={() => void importIds(missing)}
        >
          Adaugă în cont ({missing.length})
        </button>
      )}
      <label>
        Fișier descărcat din galeria demo
        <input
          type="file"
          accept=".json,application/json"
          disabled={!account.ready || account.saving}
          onChange={async (event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (!file) return;
            try {
              if (file.size > 32768) throw Error();
              await importIds(readChoices(await file.text()));
            } catch {
              setMessage("Alege un fișier JSON de favorite Sarbato.");
            }
          }}
        />
      </label>
      {message && <div role="status">{message}</div>}
    </details>
  );
}

export function FavoriteButton({
  choices,
  template,
  withLabel = false,
}: {
  choices: Choices;
  template: Template;
  withLabel?: boolean;
}) {
  const saved = choices.favorites.ids.includes(template.id);
  const label = saved ? "Elimină din favorite" : "Adaugă la favorite";
  return (
    <button
      type="button"
      className={withLabel ? s.labeled : s.heart}
      aria-label={label + " · " + template.name}
      aria-pressed={saved}
      title={label}
      disabled={
        choices.account && (!choices.account.ready || choices.account.saving)
      }
      onClick={() => choices.favorites.toggle(template.id)}
    >
      <Heart size={18} aria-hidden fill={saved ? "currentColor" : "none"} />
      {withLabel && label}
    </button>
  );
}

export function TemplateCard({
  template,
  choices,
  children,
}: {
  template: Template;
  choices: Choices;
  children: ReactNode;
}) {
  const selected = choices.pair.some((t) => t.id === template.id);
  return (
    <div className={s.card}>
      {children}
      <FavoriteButton choices={choices} template={template} />
      <button
        type="button"
        className={s.pick}
        aria-pressed={selected}
        aria-label={
          (selected ? "Scoate din comparație" : "Compară") +
          " · " +
          template.name
        }
        onClick={() => choices.togglePair(template.id)}
      >
        {selected ? (
          <Check size={16} aria-hidden />
        ) : (
          <Columns2 size={16} aria-hidden />
        )}
        {selected ? "Selectat" : "Compară"}
      </button>
    </div>
  );
}

export function ComparisonTray({
  choices: { bindTray, pair, togglePair, full, compare },
}: {
  choices: Choices;
}) {
  if (!pair.length) return null;
  return (
    <div
      ref={bindTray}
      tabIndex={-1}
      className={s.tray}
      role="group"
      aria-label="Modele de comparat"
    >
      <div className={s.row}>
        {pair.map((t) => (
          <button
            type="button"
            key={t.id}
            title={t.name}
            aria-label={"Elimină din selecție · " + t.name}
            onClick={() => togglePair(t.id)}
          >
            <span>{t.name}</span>
            <X size={15} aria-hidden />
          </button>
        ))}
        {pair.length === 1 ? (
          <span role="status">Alege încă un model</span>
        ) : (
          <button type="button" className={s.primary} onClick={compare}>
            Compară (2)
          </button>
        )}
      </div>
      {full && (
        <div role="alert">
          Poți compara două modele. Scoate unul cu × pentru a-l schimba.
        </div>
      )}
    </div>
  );
}
