"use client";
import type { CapabilityKey } from "@weddingos/contracts";
import { useState } from "react";
import { Button, Field, Input, ConfirmDialog, useToast } from "@/components/ui";
import { useShell } from "@/components/shell/shell-context";
import {
  weddingOsApi as api,
  apiErrorMessage,
  type OperationResource,
} from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";

type Props = {
  workspaceId: string;
  plan: { id: string; eventId: string };
  reload: () => Promise<void>;
};
function useOperations(reload: Props["reload"]) {
  const { bootstrap } = useWorkspace();
  const { toast } = useToast();
  const [busy, setBusy] = useState(false);
  const can = (key: CapabilityKey) => bootstrap?.membership.capabilities.includes(key);
  async function run(action: () => Promise<unknown>, title: string) {
    setBusy(true);
    try {
      await action();
      toast({ title, variant: "success" });
      await reload();
      return true;
    } catch (error) {
      toast({
        title: "Modificarea nu a fost salvată",
        description: apiErrorMessage(error),
        variant: "error",
      });
      await reload();
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, can, run };
}

export function DayListForm({
  workspaceId,
  plan,
  reload,
  list,
}: Props & { list?: OperationResource }) {
  const { busy, can, run } = useOperations(reload);
  const [title, setTitle] = useState("");
  if (!can("wedding_day.write")) return null;
  const label = list ? "Adaugă verificarea" : "Creează lista";
  return (
    <form
      className="my-3 flex flex-wrap items-end gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const saved = await run(
          () =>
            list
              ? api.createEventDayChecklistItem(workspaceId, list.id, {
                  title: title.trim(),
                  priority: "MEDIUM",
                  position: Array.isArray(list.items) ? list.items.length : 0,
                })
              : api.createDayChecklist(workspaceId, plan.id, title.trim()),
          list ? "Verificare adăugată" : "Listă creată",
        );
        if (saved) setTitle("");
      }}
    >
      <Field
        label={list ? "Verificare nouă" : "Numele listei"}
        className="min-w-0 flex-1"
      >
        <Input
          placeholder={list ? "Verifică accesul" : "Pregătirea locației"}
          required
          minLength={2}
          maxLength={200}
          disabled={busy}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </Field>
      <Button type="submit" disabled={busy || title.trim().length < 2}>
        {label}
      </Button>
    </form>
  );
}
export function DayItemButton({
  workspaceId,
  item,
  reload,
}: Omit<Props, "plan"> & { item: OperationResource }) {
  const { busy, can, run } = useOperations(reload);
  const done = ["COMPLETED", "SKIPPED"].includes(String(item.status));
  if (!can("wedding_day.transition")) return null;
  return (
    <Button
      className="ml-auto"
      variant="outline"
      size="sm"
      disabled={busy}
      onClick={() =>
        void run(
          () =>
            api.changeDayItem(workspaceId, item, done ? "REOPEN" : "COMPLETE"),
          done ? "Verificare redeschisă" : "Verificare finalizată",
        )
      }
    >
      {done ? "Redeschide" : "Finalizează"}
    </Button>
  );
}
function localTime(time: number) {
  const date = new Date(time);
  return new Date(time - date.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}
export function DaySession({
  workspaceId,
  plan,
  reload,
  session,
  start,
  end,
}: Props & {
  session?: {
    id: string;
    version: number;
    status: string;
    name: string;
    allowManualLookup: boolean;
  } | null;
  start?: string | null;
  end?: string | null;
}) {
  const { busy, can, run } = useOperations(reload);
  const { setQuickCreate } = useShell();
  const [closing, setClosing] = useState(false);
  const [name, setName] = useState("Acces principal");
  const [opens, setOpens] = useState(() =>
    localTime(start ? Date.parse(start) - 3600000 : Date.now()),
  );
  const [closes, setCloses] = useState(() =>
    localTime(end ? Date.parse(end) : Date.parse(opens) + 12 * 3600000),
  );
  const status = session?.status ?? "";
  const manage = can("check_in.manage_sessions");
  const change = (transition: string, message: string) =>
    session &&
    run(() => api.changeDaySession(workspaceId, session, transition), message);
  return (
    <section className="rounded-xl border border-line bg-surface p-4">
      <h2 className="font-semibold">
        {session?.name ?? "Sesiune de check-in"} ·{" "}
        {(
          {
            DRAFT: "Ciornă",
            READY: "Pregătită",
            OPEN: "Deschisă",
            PAUSED: "În pauză",
            CLOSED: "Închisă",
          } as Record<string, string>
        )[status] ?? "Neconfigurată"}
      </h2>
      {manage && (!session || status === "CLOSED") && (
        <form
          className="mt-3 flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void run(
              () =>
                api.createDaySession(workspaceId, {
                  name,
                  weddingEventId: plan.eventId,
                  planId: plan.id,
                  opensAt: new Date(opens).toISOString(),
                  closesAt: new Date(closes).toISOString(),
                  allowManualLookup: true,
                  allowHouseholdCheckIn: true,
                }),
              "Sesiune creată",
            );
          }}
        >
          <Field label="Numele sesiunii">
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              minLength={2}
              maxLength={180}
            />
          </Field>
          <Field label="Început · ora locală">
            <Input
              type="datetime-local"
              value={opens}
              onChange={(e) => setOpens(e.target.value)}
              required
            />
          </Field>
          <Field label="Sfârșit · ora locală">
            <Input
              type="datetime-local"
              value={closes}
              onChange={(e) => setCloses(e.target.value)}
              required
            />
          </Field>
          <Button
            type="submit"
            disabled={busy || closes <= opens || name.trim().length < 2}
          >
            Creează sesiunea
          </Button>
          {closes <= opens && (
            <p role="alert">Sfârșitul trebuie să fie după început.</p>
          )}
        </form>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {manage && status === "DRAFT" && (
          <Button
            disabled={busy}
            onClick={() => void change("MARK_READY", "Sesiune pregătită")}
          >
            Pregătește sesiunea
          </Button>
        )}
        {manage && status === "READY" && (
          <Button
            disabled={busy}
            onClick={() => void change("OPEN", "Sesiune deschisă")}
          >
            Deschide sesiunea
          </Button>
        )}
        {status === "OPEN" &&
          session?.allowManualLookup &&
          can("check_in.override") &&
          can("check_in.write") &&
          can("guest.read") && (
            <Button onClick={() => setQuickCreate("manual_check_in")}>
              Check-in manual
            </Button>
          )}
        {manage && status === "OPEN" && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => void change("PAUSE", "Acces suspendat")}
          >
            Suspendă accesul
          </Button>
        )}
        {manage && status === "PAUSED" && (
          <Button
            disabled={busy}
            onClick={() => void change("RESUME", "Acces reluat")}
          >
            Reia accesul
          </Button>
        )}
        {manage && ["OPEN", "PAUSED"].includes(status) && (
          <Button
            disabled={busy}
            variant="outline"
            onClick={() => setClosing(true)}
          >
            Închide sesiunea
          </Button>
        )}
      </div>
      <p className="mt-2 text-sm text-muted">
        Programul este orientativ. Accesul se deschide și se închide manual.
        Manifestul este disponibil din Exportă.
      </p>
      <ConfirmDialog
        open={closing}
        title="Închizi accesul?"
        description="Nu vei mai putea înregistra sosiri în această sesiune. Manifestul rămâne disponibil."
        confirmLabel="Confirmă închiderea"
        onClose={() => setClosing(false)}
        onConfirm={async () => {
          setClosing(false);
          await change("CLOSE", "Sesiune închisă");
        }}
      />
    </section>
  );
}
