"use client";
import { useCallback, useEffect, useState } from "react";
import {
  apiErrorMessage,
  weddingOsApi as api,
  type OperationResource as Row,
} from "@/lib/api/client";
import { collectPages } from "@/lib/api/collect-pages";
import {
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  Field,
  Input,
  Select,
  useToast,
} from "@/components/ui";

type Gallery = Row & {
  items: { moment: { id: string; caption?: string } }[];
  householdIds: string[];
};
type Choice = { id: string; name: string };
export function Galleries({
  workspaceId,
  moments,
  capabilities,
  refresh,
}: {
  workspaceId: string;
  moments: Row[];
  capabilities: string[];
  refresh: () => Promise<void>;
}) {
  const { toast } = useToast();
  const [rows, setRows] = useState<Gallery[]>([]);
  const [events, setEvents] = useState<Choice[]>([]);
  const [families, setFamilies] = useState<Choice[]>([]);
  const [selected, setSelected] = useState("");
  const [name, setName] = useState("");
  const [event, setEvent] = useState("");
  const [restricted, setRestricted] = useState(false);
  const [ids, setIds] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);
  const canEdit = capabilities.includes("gallery.write");
  const canTarget = capabilities.includes("guest.read");
  const load = useCallback(async () => {
    try {
      const result = await api.galleries(workspaceId);
      setRows(result.items as Gallery[]);
      if (canEdit) {
        const center = await api.eventDayCommandCenter(workspaceId);
        const available = center.availableEvents as {
          id: string;
          title: string;
        }[];
        setEvents(available.map((e) => ({ id: e.id, name: e.title })));
        setEvent(
          (prev) =>
            prev ||
            String(
              (center.plan as { eventId?: string } | null)?.eventId ??
                available[0]?.id ??
                "",
            ),
        );
      }
      setError("");
    } catch (e) {
      setError(apiErrorMessage(e));
    }
  }, [workspaceId, canEdit]);
  useEffect(() => {
    const timer = setTimeout(() => void load(), 0);
    window.addEventListener("weddingos:planning-changed", load);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("weddingos:planning-changed", load);
    };
  }, [load]);
  useEffect(() => {
    if (!restricted || !canTarget) return;
    let alive = true;
    collectPages((cursor) => api.households(workspaceId, undefined, cursor))
      .then((values) => {
        if (alive) setFamilies(values);
      })
      .catch((e) => {
        if (alive) setError(apiErrorMessage(e));
      });
    return () => {
      alive = false;
    };
  }, [restricted, workspaceId, canTarget]);
  const current = rows.find((r) => r.id === selected) ?? rows[0];
  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <h2 className="font-brand text-xl font-semibold">
          Galerii pentru invitați
        </h2>
        <p className="text-sm text-muted">
          Aprobarea permite selectarea fotografiei. Invitații văd colecția după
          publicare.
        </p>
        {error && <p role="alert">{error}</p>}
        {canEdit && (
          <details>
            <summary className="cursor-pointer font-semibold text-brand">
              Galerie nouă
            </summary>
            <form
              className="mt-4 grid gap-3 sm:grid-cols-2"
              onSubmit={async (e) => {
                e.preventDefault();
                setCreating(true);
                try {
                  const row = await api.createGallery(workspaceId, {
                    weddingEventId: event,
                    name: name.trim(),
                    visibility: restricted
                      ? "HOUSEHOLDS"
                      : "GUESTS_WITH_ACCESS",
                    householdIds: restricted ? ids : [],
                  });
                  setSelected(row.id);
                  setName("");
                  setIds([]);
                  setRestricted(false);
                  await load();
                  toast({ title: "Ciornă creată", variant: "success" });
                } catch (e) {
                  setError(apiErrorMessage(e));
                } finally {
                  setCreating(false);
                }
              }}
            >
              <Field label="Numele galeriei">
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  minLength={2}
                  maxLength={180}
                  required
                />
              </Field>
              <Field label="Evenimentul galeriei">
                <Select
                  value={event}
                  onChange={(e) => setEvent(e.target.value)}
                  required
                >
                  {events.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Cine poate vedea galeria">
                <Select
                  value={restricted ? "family" : "all"}
                  onChange={(e) => setRestricted(e.target.value === "family")}
                >
                  <option value="all">Toți invitații cu acces</option>
                  {canTarget && (
                    <option value="family">Doar familiile selectate</option>
                  )}
                </Select>
              </Field>
              {restricted && (
                <fieldset className="max-h-44 overflow-auto rounded-lg border border-line p-2">
                  <legend>Familii · {ids.length} selectate</legend>
                  {families.map((f) => (
                    <label key={f.id} className="flex items-center gap-2 p-1">
                      <input
                        type="checkbox"
                        checked={ids.includes(f.id)}
                        onChange={(e) =>
                          setIds(
                            e.target.checked
                              ? [...ids, f.id]
                              : ids.filter((i) => i !== f.id),
                          )
                        }
                      />
                      {f.name}
                    </label>
                  ))}
                </fieldset>
              )}
              <Button
                type="submit"
                disabled={
                  creating ||
                  !event ||
                  name.trim().length < 2 ||
                  (restricted && !ids.length)
                }
              >
                Creează galeria
              </Button>
            </form>
          </details>
        )}
        {current && (
          <>
            <Field label="Colecția activă">
              <Select
                value={current.id}
                onChange={(e) => setSelected(e.target.value)}
              >
                {rows.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name} ·{" "}
                    {g.status === "PUBLISHED" ? "Publicată" : "Ciornă"}
                  </option>
                ))}
              </Select>
            </Field>
            <Collection
              key={current.id + ":" + current.version}
              row={current}
              workspaceId={workspaceId}
              canEdit={canEdit}
              canPublish={capabilities.includes("gallery.publish")}
              moments={moments}
              reload={async () => {
                await load();
                await refresh();
              }}
            />
          </>
        )}
      </CardContent>
    </Card>
  );
}
function Collection({
  row,
  workspaceId,
  canEdit,
  canPublish,
  moments,
  reload,
}: {
  row: Gallery;
  workspaceId: string;
  canEdit: boolean;
  canPublish: boolean;
  moments: Row[];
  reload: () => Promise<void>;
}) {
  const { toast } = useToast();
  const saved = row.items.map((i) => i.moment.id);
  const [order, setOrder] = useState(saved);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState("");
  const published = row.status === "PUBLISHED";
  const eligible = moments.filter(
    (m) =>
      m.weddingEventId === row.weddingEventId &&
      ["APPROVED", "PUBLISHED"].includes(String(m.status)),
  );
  const audience =
    row.visibility === "HOUSEHOLDS"
      ? row.householdIds.length + " familii selectate"
      : row.visibility === "PRIVATE_ORGANIZERS"
        ? "Doar organizatori"
        : "Toți invitații cu acces";
  function move(i: number, step: number) {
    const next = [...order];
    [next[i], next[i + step]] = [next[i + step], next[i]];
    setOrder(next);
  }
  async function save(changeState: boolean) {
    setBusy(true);
    setError("");
    try {
      if (changeState) await api.toggleGallery(workspaceId, row, !published);
      else await api.setGalleryItems(workspaceId, row, order);
      toast({
        title: changeState
          ? published
            ? "Galerie retrasă"
            : "Galerie publicată"
          : "Selecție salvată",
        variant: "success",
      });
      await reload();
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  }
  return (
    <div className="space-y-3">
      <p className="text-sm font-semibold">
        {published ? "Publicată" : "Ciornă"} · {audience} · {order.length}{" "}
        momente
      </p>
      {published && (
        <p className="text-sm text-muted">
          Retrage galeria înainte de a schimba selecția.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      <ol>
        {order.map((id, i) => (
          <li
            className="flex flex-wrap items-center gap-2 border-b border-line py-2 text-sm"
            key={id}
          >
            <span className="mr-auto">
              {i + 1}.{" "}
              {String(
                eligible.find((m) => m.id === id)?.caption ||
                  "Moment " + id.slice(0, 8),
              )}
            </span>
            {!published && canEdit && (
              <>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={busy || i === 0}
                  onClick={() => move(i, -1)}
                >
                  Sus
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={busy || i === order.length - 1}
                  onClick={() => move(i, 1)}
                >
                  Jos
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => setOrder(order.filter((m) => m !== id))}
                >
                  Elimină
                </Button>
              </>
            )}
          </li>
        ))}
      </ol>
      {!published && canEdit && (
        <div className="flex flex-wrap gap-2">
          {eligible
            .filter((m) => !order.includes(m.id))
            .map((m) => (
              <Button
                variant="outline"
                size="sm"
                key={m.id}
                disabled={busy}
                onClick={() => setOrder([...order, m.id])}
              >
                Adaugă · {String(m.caption || m.id.slice(0, 8))}
              </Button>
            ))}
          {!eligible.length && (
            <p className="text-sm text-muted">
              Aprobă mai întâi un moment din acest eveniment.
            </p>
          )}
          <Button disabled={busy} onClick={() => void save(false)}>
            Salvează selecția
          </Button>
        </div>
      )}
      {canPublish && (
        <Button
          disabled={
            busy ||
            (!published && (!order.length || order.join() !== saved.join()))
          }
          onClick={() => setConfirm(true)}
        >
          {published ? "Retrage galeria" : "Publică galeria"}
        </Button>
      )}
      <ConfirmDialog
        open={confirm}
        loading={busy}
        onClose={() => setConfirm(false)}
        onConfirm={() => void save(true)}
        title={published ? "Retragi galeria?" : "Publici galeria?"}
        description={
          published
            ? "Colecția va reveni în ciornă. Materialele din alte galerii publicate rămân vizibile."
            : row.name + " · " + audience + " · " + order.length + " momente"
        }
        confirmLabel={published ? "Confirmă retragerea" : "Confirmă publicarea"}
      />
    </div>
  );
}
