"use client";
import { useEffect, useMemo, useSyncExternalStore } from "react";
import { weddingOsApi } from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";
import { accountFavorites } from "@/lib/invitations/account-favorites";
import { useTemplateChoices } from "./template-choices";

const signal = "sarbato.invitation.favorites.refresh";
function notify() {
  window.dispatchEvent(new Event(signal));
  try {
    window.localStorage.setItem(signal, String(Date.now()));
  } catch {
    /* Focus and polling also refresh private tabs. */
  }
}

export function useAccountChoices(active: boolean, initialFavorites = false) {
  const { user, demoMode } = useWorkspace();
  const userId = demoMode ? null : user?.user.id;
  const store = useMemo(
    () =>
      accountFavorites(
        userId ?? "",
        (change) =>
          change
            ? weddingOsApi.changeInvitationFavorites({
                ...change,
                expectedUserId: userId!,
              })
            : weddingOsApi.invitationFavorites(),
        notify,
      ),
    [userId],
  );
  const state = useSyncExternalStore(
    store.subscribe,
    store.snapshot,
    store.snapshot,
  );
  useEffect(() => {
    if (!active || !userId) return;
    function refresh() {
      if (document.visibilityState === "visible") void store.refresh();
    }
    function storage(event: StorageEvent) {
      if (event.key === signal) refresh();
    }
    refresh();
    const interval = window.setInterval(refresh, 20000);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("focus", refresh);
    window.addEventListener("pageshow", refresh);
    window.addEventListener("storage", storage);
    window.addEventListener(signal, refresh);
    return () => {
      clearInterval(interval);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("pageshow", refresh);
      window.removeEventListener("storage", storage);
      window.removeEventListener(signal, refresh);
    };
  }, [store, userId, active]);
  return useTemplateChoices(
    initialFavorites,
    demoMode
      ? undefined
      : {
          userId: userId ?? "",
          ...state,
          toggle: store.toggle,
          save: store.save,
          refresh: store.refresh,
        },
  );
}
