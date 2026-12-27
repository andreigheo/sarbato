"use client";
import { useCallback, useEffect, useState } from "react";
import { Plus, Workflow } from "lucide-react";
import {
  Badge,
  Button,
  EmptyState,
  PageHeader,
  useToast,
  ConfirmDialog,
} from "@/components/ui";
import {
  apiErrorMessage,
  type AutomationRuleResource as Rule,
  type OperationResource as Row,
  weddingOsApi as api,
} from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";
import {
  AutomationEditor,
  actions,
  fields,
  ops,
  triggers,
} from "@/components/automation-editor";

const states: Record<string, string> = {
  active: "Activă",
  paused: "În pauză",
  draft: "Ciornă",
  archived: "Arhivată",
  WAITING_APPROVAL: "Așteaptă aprobarea",
  COMPLETED: "Finalizată",
  CANCELLED: "Respinsă",
  QUEUED: "În coadă",
  RUNNING: "În lucru",
  FAILED: "Eșuată",
};
type Decision = "approve" | "reject" | "retry";
export default function AutomationsPage() {
  const { currentWorkspace, demoMode, bootstrap } = useWorkspace();
  const { toast } = useToast();
  const id = currentWorkspace?.id;
  const caps = bootstrap?.membership.capabilities ?? [];
  const history = caps.includes("automation.view_executions");
  const execute = caps.includes("automation.execute");
  const edit = caps.includes("automation.write") && !demoMode;
  const [rules, setRules] = useState<Rule[]>([]),
    [runs, setRuns] = useState<Record<string, Row[]>>({}),
    [open, setOpen] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [loaded, setLoaded] = useState(""),
    [confirm, setConfirm] = useState<{
      rule: Rule;
      row?: Row;
      decision?: Decision;
    } | null>(null);
  const load = useCallback(async () => {
    if (!id || demoMode) return;
    try {
      const list = (await api.automationRules(id)).items;
      const entries = history
        ? await Promise.all(
            list.map(
              async (r) =>
                [
                  r.id,
                  (await api.automationExecutions(id, r.id)).items,
                ] as const,
            ),
          )
        : [];
      setRules(list);
      setRuns(Object.fromEntries(entries));
      setLoaded(id);
      setError("");
    } catch (e) {
      setError(apiErrorMessage(e));
    }
  }, [id, demoMode, history]);
  useEffect(() => {
    const timer = setTimeout(() => void load(), 0);
    window.addEventListener("focus", load);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("focus", load);
    };
  }, [load]);
  async function perform(
    rule: Rule,
    command: "activate" | "pause" | "DRY_RUN" | "EXECUTE" | Decision,
    row?: Row,
  ) {
    if (!id || busy || demoMode) return;
    setBusy(true);
    try {
      let message = "Regula a fost actualizată";
      if (command === "activate" || command === "pause")
        await api.changeAutomation(id, rule, command);
      else {
        const response =
          command === "DRY_RUN" || command === "EXECUTE"
            ? await api.executeAutomationRule(
                id,
                rule.id,
                rule.version,
                command,
              )
            : await api.resolveAutomation(id, row!, command);
        message =
          command === "reject"
            ? "Execuție respinsă"
            : response.job
              ? "Execuție în coadă"
              : "Verifică istoricul execuției";
        if (response.job) {
          for (let attempt = 0; attempt < 40; attempt++) {
            const job = await api.job(response.job.id);
            if (job.status === "completed") {
              message =
                command === "DRY_RUN"
                  ? "Simulare finalizată fără efecte"
                  : "Execuție finalizată";
              break;
            }
            if (["failed", "dead_letter", "cancelled"].includes(job.status))
              throw new Error(job.error?.message || "Execuția a eșuat.");
            await new Promise((resolve) => setTimeout(resolve, 500));
          }
        } else if (command === "EXECUTE")
          message = "Cererea așteaptă aprobarea";
      }
      toast({ title: message, variant: "success" });
    } catch (e) {
      toast({
        title: "Comanda nu a fost finalizată",
        description: apiErrorMessage(e),
        variant: "error",
      });
    } finally {
      await load();
      setConfirm(null);
      setBusy(false);
    }
  }
  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <PageHeader
        title="Automatizări"
        description="Simulează acțiunile înainte de activare. Simularea arată pașii configurați fără a modifica datele."
        actions={
          <>
            <Button
              variant="outline"
              disabled={busy || demoMode}
              onClick={() => void load()}
            >
              Actualizează
            </Button>
            <Button disabled={!edit} onClick={() => setOpen(true)}>
              <Plus className="size-4" />
              Regulă nouă
            </Button>
          </>
        }
      />
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
      {demoMode ? (
        <p>Conectează-te pentru a crea și testa reguli.</p>
      ) : loaded !== id ? (
        !error && <p>Se încarcă regulile…</p>
      ) : !rules.length ? (
        <EmptyState
          icon={Workflow}
          title="Nu există automatizări"
          description="Creează prima regulă și verifică pașii în simulare."
        />
      ) : (
        rules.map((rule) => {
          const rows = runs[rule.id] ?? [];
          const active = rule.status === "active";
          const manual =
            rule.triggerType === "MANUAL" && !rule.conditions?.length;
          return (
            <section
              key={rule.id}
              data-result-id={rule.id}
              className="space-y-4 rounded-xl border border-line bg-surface p-5 text-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="break-words text-lg font-semibold">
                  {rule.name}
                </h2>
                <Badge variant={active ? "success" : "neutral"}>
                  {states[rule.status ?? ""]}
                </Badge>
              </div>
              {rule.description && <p>{rule.description}</p>}
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg bg-subtle p-3">
                  <strong>
                    {triggers[rule.triggerType] ?? rule.triggerType}
                  </strong>
                  {rule.conditions?.map((c) => (
                    <p key={c.id} className="break-words">
                      {fields[String(c.field)]} {ops[String(c.operator)]}{" "}
                      {String(c.value)}
                    </p>
                  ))}
                  <p className="mt-2 text-muted">
                    {rule.requiresApproval
                      ? "Fiecare execuție necesită un membru cu drept de aprobare."
                      : "Notificări automate fără aprobare."}
                  </p>
                </div>
                <ol className="list-inside list-decimal space-y-1 p-2">
                  {rule.actions?.map((a) => (
                    <li className="break-words" key={a.id}>
                      {actions[String(a.actionType)] ?? String(a.actionType)} ·{" "}
                      {String(
                        (a.configuration as { title?: string }).title ||
                          rule.name,
                      )}
                    </li>
                  ))}
                </ol>
              </div>
              {rule.status !== "archived" && (
                <div className="flex flex-wrap gap-2">
                  {execute && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy}
                      onClick={() => void perform(rule, "DRY_RUN")}
                    >
                      Simulează
                    </Button>
                  )}
                  {caps.includes(
                    active ? "automation.pause" : "automation.activate",
                  ) && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy}
                      onClick={() =>
                        void perform(rule, active ? "pause" : "activate")
                      }
                    >
                      {active ? "Pauză" : "Activează"}
                    </Button>
                  )}
                  {active && manual && execute && (
                    <Button
                      size="sm"
                      disabled={busy}
                      onClick={() => setConfirm({ rule })}
                    >
                      {rule.requiresApproval ? "Solicită aprobarea" : "Execută"}
                    </Button>
                  )}
                </div>
              )}
              {history && (
                <div className="space-y-2 border-t border-line pt-3">
                  <p className="font-medium">
                    {rows.length
                      ? "Ultima execuție: " +
                        (states[rows[0]?.status ?? ""] ?? rows[0]?.status)
                      : "Fără execuții"}
                  </p>
                  {rows.length > 0 && (
                    <div className="max-h-72 overflow-auto">
                      {rows.map((row) => {
                        const sim = row.mode === "DRY_RUN",
                          result = row.result as {
                            wouldExecute?: Array<{
                              configuration: { title?: string };
                            }>;
                            completedSteps?: number;
                          } | null;
                        return (
                          <div
                            key={row.id}
                            className="my-1 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-subtle p-3"
                          >
                            <div>
                              <p>
                                {sim ? "Simulare" : "Execuție"} ·{" "}
                                {states[row.status ?? ""] ?? row.status} ·{" "}
                                {new Date(String(row.createdAt)).toLocaleString(
                                  "ro-RO",
                                )}
                              </p>
                              {typeof row.reviewer === "string" && (
                                <p>Decizie · {row.reviewer}</p>
                              )}{" "}
                              {sim && result?.wouldExecute && (
                                <p className="text-muted">
                                  0 efecte reale ·{" "}
                                  {result.wouldExecute
                                    .map(
                                      (a) => a.configuration.title || rule.name,
                                    )
                                    .join(" → ")}
                                </p>
                              )}
                              {!sim && !!result?.completedSteps && (
                                <p>Pași finalizați · {result.completedSteps}</p>
                              )}
                            </div>
                            {row.status === "WAITING_APPROVAL" &&
                              caps.includes("automation.approve") && (
                                <div className="flex gap-2">
                                  <Button
                                    size="sm"
                                    variant="outline"
                                    disabled={busy}
                                    onClick={() =>
                                      setConfirm({
                                        rule,
                                        row,
                                        decision: "reject",
                                      })
                                    }
                                  >
                                    Respinge
                                  </Button>
                                  <Button
                                    size="sm"
                                    disabled={!active || busy}
                                    onClick={() =>
                                      setConfirm({
                                        rule,
                                        row,
                                        decision: "approve",
                                      })
                                    }
                                  >
                                    Aprobă
                                  </Button>
                                </div>
                              )}
                            {row.status === "FAILED" &&
                              !sim &&
                              active &&
                              execute && (
                                <Button
                                  size="sm"
                                  disabled={busy}
                                  onClick={() =>
                                    setConfirm({ rule, row, decision: "retry" })
                                  }
                                >
                                  Reîncearcă
                                </Button>
                              )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </section>
          );
        })
      )}
      {open && id && edit && (
        <AutomationEditor
          key={id}
          workspaceId={id}
          close={() => setOpen(false)}
          saved={load}
        />
      )}
      {confirm && (
        <ConfirmDialog
          open
          title={
            confirm.decision === "reject"
              ? "Respingi execuția?"
              : confirm.decision === "retry"
                ? "Reiei execuția eșuată?"
                : confirm.decision === "approve"
                  ? "Aprobi execuția?"
                  : confirm.rule.requiresApproval
                    ? "Trimiți spre aprobare?"
                    : "Execuți regula?"
          }
          description={
            confirm.rule.name +
            " · " +
            confirm.rule.actions
              ?.map((a) =>
                String(
                  (a.configuration as { title?: string }).title || a.actionType,
                ),
              )
              .join(" → ")
          }
          loading={busy}
          confirmLabel="Confirmă"
          onClose={() => setConfirm(null)}
          onConfirm={() =>
            void perform(
              confirm.rule,
              confirm.decision ?? "EXECUTE",
              confirm.row,
            )
          }
        />
      )}
    </div>
  );
}
