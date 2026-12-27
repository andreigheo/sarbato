"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  useToast,
} from "@/components/ui";
import {
  weddingOsApi as api,
  apiErrorMessage,
  type OperationResource as Row,
} from "@/lib/api/client";
type Center = {
  plan: { id: string; title: string; status: string; version: number } | null;
  closure?: {
    listsOpen: number;
    incidentsOpen: number;
    sessionsOpen: number;
    tasksOpen: number;
  };
  media: { pendingReview: number };
};
export function Closure({
  workspaceId,
  canClose,
  pending,
}: {
  workspaceId: string;
  canClose: boolean;
  pending: number;
}) {
  const { toast } = useToast();
  const [data, setData] = useState<Center>();
  const [history, setHistory] = useState<Row[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const load = useCallback(async () => {
    try {
      const center = (await api.eventDayCommandCenter(workspaceId)) as Center;
      if (!center.plan)
        setHistory(
          (await api.eventDayPlans(workspaceId)).items.filter(
            (p) => p.status === "COMPLETED",
          ),
        );
      setData(center);
      setError("");
    } catch (e) {
      setError(apiErrorMessage(e));
    }
  }, [workspaceId]);
  useEffect(() => {
    const timer = setTimeout(() => void load(), 0);
    return () => clearTimeout(timer);
  }, [load, pending]);
  const plan = data?.plan;
  const checks = data?.closure;
  const eligible = plan && ["LIVE", "PAUSED"].includes(plan.status);
  const count = checks
    ? checks.listsOpen +
      checks.incidentsOpen +
      checks.sessionsOpen +
      Math.max(pending, checks.tasksOpen)
    : pending;
  async function close() {
    if (!plan || count || busy) return;
    setBusy(true);
    try {
      await api.transitionEventDayPlan(
        workspaceId,
        plan.id,
        plan.version,
        "complete",
      );
      toast({ title: "Eveniment închis", variant: "success" });
    } catch (e) {
      toast({
        title: "Evenimentul a rămas deschis",
        description: apiErrorMessage(e),
        variant: "error",
      });
    } finally {
      await load();
      setOpen(false);
      setBusy(false);
    }
  }
  return (
    <Card>
      <CardContent className="space-y-3 p-5 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-brand text-xl font-semibold">
            {plan?.title ??
              (history.length
                ? "Eveniment închis"
                : "Închiderea evenimentului")}
          </h2>
          <Button
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={() => void load()}
          >
            Verifică restanțele
          </Button>
        </div>
        {error ? (
          <p role="alert">{error}</p>
        ) : !data ? (
          <p>Verificăm planul…</p>
        ) : plan && checks ? (
          <>
            <div className="grid gap-3 sm:grid-cols-4">
              <Link
                href="/event-day?checklistItem=all"
                className="rounded-lg bg-subtle p-3"
              >
                Verificări deschise · {checks.listsOpen}
              </Link>
              <Link
                href="/event-day?incident=all"
                className="rounded-lg bg-subtle p-3"
              >
                Incidente active · {checks.incidentsOpen}
              </Link>
              <Link
                href="/event-day?checkInSession=all"
                className="rounded-lg bg-subtle p-3"
              >
                Sesiuni active · {checks.sessionsOpen}
              </Link>
              <p className="rounded-lg bg-subtle p-3">
                Pași rămași · {Math.max(pending, checks.tasksOpen)}
              </p>
            </div>
            <p className="text-muted">
              Închiderea finalizează planul operațional. Plățile, documentele și
              galeriile rămân accesibile separat. Momente de verificat ·{" "}
              {data.media.pendingReview}.
            </p>
            {!eligible ? (
              <Link className="text-brand underline" href="/event-day">
                Publică și pornește planul înainte de finalizare
              </Link>
            ) : !canClose ? (
              <p>
                Numai un organizator cu drept de coordonare live poate închide
                planul.
              </p>
            ) : (
              <Button
                disabled={busy || count > 0}
                onClick={() => setOpen(true)}
              >
                Închide evenimentul
              </Button>
            )}
          </>
        ) : history.length ? (
          <p>
            {history[0].name} ·{" "}
            <Link className="text-brand underline" href="/archive">
              Vezi istoricul în arhivă
            </Link>
          </p>
        ) : (
          <Link href="/event-day" className="text-brand underline">
            Configurează planul zilei
          </Link>
        )}
        <ConfirmDialog
          open={open}
          title="Închizi evenimentul?"
          description="Coordonarea live se încheie definitiv pentru acest plan. Istoricul va fi disponibil în Arhivă."
          confirmLabel="Confirmă închiderea"
          onClose={() => setOpen(false)}
          onConfirm={() => void close()}
          loading={busy}
        />
      </CardContent>
    </Card>
  );
}
