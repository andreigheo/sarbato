import type { InvitationFavorites } from "@weddingos/contracts";
import { readChoices, type TemplateId } from "./template-choices";

type Change = { templateIds: TemplateId[]; favorite: boolean };
type State = {
  ids: TemplateId[];
  ready: boolean;
  saving: boolean;
  error: string;
};
const initial: State = { ids: [], ready: false, saving: false, error: "" };

// Each store belongs to one signed-in identity. Write deltas, never a browser
// snapshot: adding an item on another phone must not undo existing choices.
export function accountFavorites(
  userId: string,
  request: (change?: Change) => Promise<InvitationFavorites>,
  notify: () => void,
) {
  let state = initial;
  let revision = 0;
  let reading = false;
  const listeners = new Set<() => void>();
  function publish(next: State) {
    state = next;
    listeners.forEach((listener) => listener());
  }
  function accept(data: InvitationFavorites) {
    if (data.userId !== userId) {
      publish({ ...initial, error: "Contul s-a schimbat. Reîncarcă pagina." });
      return false;
    }
    publish({
      ids: readChoices(JSON.stringify(data.templateIds)),
      ready: true,
      saving: false,
      error: "",
    });
    return true;
  }
  function failure(error: unknown, writing: boolean) {
    const status =
      error && typeof error === "object" && "status" in error
        ? error.status
        : null;
    if (status === 401 || status === 403) {
      publish({ ...initial, error: "Verifică sesiunea și reîncarcă pagina." });
    } else {
      publish({
        ...state,
        saving: false,
        error: writing
          ? "Salvarea nu a fost confirmată. Verifică lista."
          : "Nu am putut actualiza favoritele.",
      });
    }
  }
  async function refresh() {
    if (reading || state.saving) return;
    reading = true;
    const current = revision;
    try {
      const data = await request();
      if (current === revision) accept(data);
    } catch (error) {
      if (current === revision) failure(error, false);
    } finally {
      reading = false;
    }
  }
  async function save(templateIds: TemplateId[], favorite: boolean) {
    if (!state.ready || state.saving || !templateIds.length) return false;
    revision++;
    publish({ ...state, saving: true, error: "" });
    try {
      const saved = accept(await request({ templateIds, favorite }));
      if (saved) notify();
      return saved;
    } catch (error) {
      failure(error, true);
      return false;
    }
  }
  return {
    subscribe: (listener: () => void) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    snapshot: () => state,
    refresh,
    save,
    toggle: (id: TemplateId) => save([id], !state.ids.includes(id)),
  };
}
