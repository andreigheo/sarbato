"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  CheckCircle2,
  Gauge,
  Plus,
  ShieldAlert,
} from "lucide-react";
import {
  Badge,
  Button,
  EmptyState,
  Field,
  Select,
  Input,
  Modal,
  PageHeader,
  Textarea,
  useToast,
} from "@/components/ui";
import {
  apiErrorMessage,
  type RiskResource,
  weddingOsApi,
} from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";

export default function RiskDetailPage() {
  const params = useParams<{ id: string }>();
  const { currentWorkspace, demoMode, bootstrap } = useWorkspace();
  const [team, setTeam] = React.useState<{ id: string; name: string }[]>([]);
  const [owner, setOwner] = React.useState("");
  const caps = bootstrap?.membership.capabilities;
  const writable = caps?.includes("risk.write");
  const [risk, setRisk] = React.useState<RiskResource | null>(null);
  const signal = risk?.signals?.[0];
  const suggested =
    team.find((m) => m.id === signal?.evidence.assignee) ??
    team.find((m) => m.id === bootstrap?.membership.id);
  const prior = risk?.assessments?.[1];
  React.useEffect(() => {
    if (!currentWorkspace || demoMode || !caps?.includes("team.read")) return;
    let live = true;
    weddingOsApi
      .team(currentWorkspace.id)
      .then((result) => {
        if (live) setTeam(result.members.filter((m) => m.status === "active"));
      })
      .catch(() => {
        if (live) setTeam([]);
      });
    return () => {
      live = false;
    };
  }, [currentWorkspace, demoMode, caps]);
  const { toast } = useToast();
  const [loading, setLoading] = React.useState(true);
  const [title, setTitle] = React.useState("");
  const [assessmentOpen, setAssessmentOpen] = React.useState(false);
  const [probability, setProbability] = React.useState(3);
  const [impact, setImpact] = React.useState(3);
  const [assessmentReason, setAssessmentReason] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      setRisk(await weddingOsApi.risk(currentWorkspace.id, params.id));
    } catch (error) {
      toast({
        title: "Riscul nu a putut fi încărcat",
        description: apiErrorMessage(error),
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [currentWorkspace, demoMode, params.id, toast]);

  React.useEffect(() => {
    const timeout = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timeout);
  }, [load]);

  async function mutate(action: () => Promise<unknown>) {
    if (busy) return;
    setBusy(true);
    try {
      await action();
      await load();
      setOwner("");
    } catch (e) {
      toast({
        title: "Modificarea nu a fost salvată",
        description: apiErrorMessage(e),
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  }
  const addMitigation = async () => {
    if (!currentWorkspace || !risk || !title.trim() || busy) return;
    setBusy(true);
    try {
      await weddingOsApi.addRiskMitigation(currentWorkspace.id, risk.id, {
        title,
        ownerMembershipId: risk.ownerMembershipId ?? undefined,
      });
      setTitle("");
      await load();
      toast({ title: "Atenuarea a fost adăugată", variant: "success" });
    } catch (error) {
      toast({
        title: "Atenuarea nu a fost salvată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
    setBusy(false);
  };

  const assess = async () => {
    if (!currentWorkspace || !risk) return;
    setBusy(true);
    try {
      await weddingOsApi.assessRisk(
        currentWorkspace.id,
        risk.id,
        risk.version,
        {
          probability,
          impact,
          reason: assessmentReason || undefined,
        },
      );
      setAssessmentOpen(false);
      await load();
      toast({ title: "Evaluarea riscului a fost salvată", variant: "success" });
    } catch (error) {
      toast({
        title: "Evaluarea nu a fost salvată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  const transition = async (name: "START_MITIGATION" | "RESOLVE") => {
    if (!currentWorkspace || !risk) return;
    setBusy(true);
    try {
      await weddingOsApi.transitionRisk(
        currentWorkspace.id,
        risk.id,
        risk.version,
        name,
        name === "RESOLVE"
          ? "Riscul a fost verificat și închis din registru."
          : "A început aplicarea măsurilor de atenuare.",
      );
      await load();
      toast({
        title:
          name === "RESOLVE" ? "Riscul a fost rezolvat" : "Atenuarea a început",
        variant: "success",
      });
    } catch (error) {
      toast({
        title: "Tranziția nu a fost aplicată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  if (!loading && !risk)
    return (
      <EmptyState
        icon={ShieldAlert}
        title="Riscul nu este disponibil"
        description="Verifică workspace-ul și drepturile de acces."
      />
    );

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <PageHeader
        title={risk?.title ?? "Se încarcă…"}
        description={
          risk
            ? `${risk.category} · scor ${risk.score}/25 · ${risk.source}`
            : undefined
        }
        actions={
          <>
            {risk ? (
              <Button
                variant="outline"
                size="sm"
                disabled={busy || !caps?.includes("risk.assess")}
                onClick={() => {
                  setProbability(risk.probability);
                  setImpact(risk.impact);
                  setAssessmentOpen(true);
                }}
              >
                <Gauge className="size-4" /> Reevaluează
              </Button>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              onClick={() => window.history.back()}
            >
              <ArrowLeft className="size-4" /> Înapoi
            </Button>
          </>
        }
      />
      {risk ? (
        <>
          <div className="grid gap-3 sm:grid-cols-4">
            <Card label="Probabilitate" value={`${risk.probability}/5`} />
            <Card label="Impact" value={`${risk.impact}/5`} />
            <Card label="Nivel" value={risk.level} />
            <Card label="Status" value={risk.status ?? "open"} />
          </div>
          <section className="space-y-3 rounded-xl border border-line bg-surface p-5 text-sm">
            <h2 className="font-semibold">Cauză și responsabil</h2>
            {risk.signals?.map((s) => (
              <div key={s.id} className="space-y-1 rounded-lg bg-subtle p-3">
                <strong>
                  {s.signalType === "blocked"
                    ? "Sarcină blocată"
                    : s.sourceType === "Task"
                      ? "Sarcină întârziată"
                      : "Reper întârziat"}
                </strong>
                <p>
                  {[
                    s.evidence.status,
                    s.evidence.priority,
                    s.evidence.deadline &&
                      "Termen " +
                        new Date(s.evidence.deadline).toLocaleString("ro-RO"),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                <p className="text-muted">
                  Detectat la {new Date(s.detectedAt).toLocaleString("ro-RO")} ·{" "}
                  {s.evidence.rulesVersion}
                </p>
                <Link
                  className="text-brand underline"
                  href={
                    s.sourceType === "Task"
                      ? "/plan?task=" + s.sourceId
                      : "/timeline?milestone=" + s.sourceId
                  }
                >
                  Vezi sursa
                </Link>
              </div>
            ))}
            {prior && (
              <p>
                Scor anterior {prior.score}/25 → scor actual {risk.score}/25 ·{" "}
                {prior.score > risk.score
                  ? "risc redus"
                  : prior.score < risk.score
                    ? "risc crescut"
                    : "fără schimbare"}
              </p>
            )}
            <p>
              Responsabil ·{" "}
              {risk.ownerMembershipId
                ? (team.find((m) => m.id === risk.ownerMembershipId)?.name ??
                  "Membru desemnat")
                : "Nealocat"}
            </p>
            {suggested && !risk.ownerMembershipId && (
              <p>
                Sugestie · {suggested.name} (
                {signal?.evidence.assignee === suggested.id
                  ? "responsabilul sarcinii"
                  : "membrul care verifică riscul"}
                )
              </p>
            )}
            {writable && team.length > 0 && currentWorkspace && (
              <div className="flex flex-wrap items-end gap-2">
                <Field label="Responsabil risc">
                  <Select
                    value={
                      owner || risk.ownerMembershipId || suggested?.id || ""
                    }
                    onChange={(e) => setOwner(e.target.value)}
                  >
                    <option value="" disabled>
                      Alege un membru
                    </option>
                    {team.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.name}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Button
                  disabled={
                    busy ||
                    !(owner || suggested) ||
                    (owner || risk.ownerMembershipId || suggested?.id) ===
                      risk.ownerMembershipId
                  }
                  onClick={() =>
                    void mutate(() =>
                      weddingOsApi.updateRisk(
                        currentWorkspace.id,
                        risk.id,
                        risk.version,
                        { ownerMembershipId: owner || suggested?.id },
                      ),
                    )
                  }
                >
                  Desemnează
                </Button>
              </div>
            )}
            {risk.contingencyPlans?.map((plan) => (
              <Link
                className="block text-brand underline"
                key={plan.id}
                href={"/contingency-plans/" + plan.id}
              >
                Plan B · {plan.title}
              </Link>
            ))}
          </section>
          <section className="rounded-xl border border-line bg-surface p-5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold text-ink">Plan de atenuare</h2>
                <p className="text-sm text-muted">
                  Acțiuni persistente legate de acest risc.
                </p>
              </div>
              <Link
                className="text-sm font-medium text-brand hover:underline"
                href={`/contingency-plans?riskId=${risk.id}`}
              >
                Construiește Plan B
              </Link>
            </div>
            <div className="mt-4 space-y-2">
              {(risk.mitigations ?? []).map((mitigation) => (
                <div
                  key={mitigation.id}
                  className="flex flex-wrap items-center gap-2 rounded-lg bg-subtle p-3 text-sm text-ink"
                >
                  {mitigation.task?.status === "COMPLETED" && (
                    <CheckCircle2 className="size-4 text-success" />
                  )}
                  {String(mitigation.title ?? "Atenuare")}
                  {mitigation.task ? (
                    <Link
                      className="ml-auto text-brand underline"
                      href={"/plan?task=" + mitigation.task.id}
                    >
                      Vezi sarcina ·{" "}
                      {mitigation.task.status === "COMPLETED"
                        ? "finalizată"
                        : "în plan"}
                    </Link>
                  ) : (
                    currentWorkspace &&
                    writable &&
                    caps?.includes("task.write") && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="ml-auto"
                        disabled={busy}
                        onClick={() =>
                          void mutate(() =>
                            weddingOsApi.mitigationTask(
                              currentWorkspace.id,
                              risk.id,
                              mitigation.id,
                            ),
                          )
                        }
                      >
                        Creează sarcină
                      </Button>
                    )
                  )}
                </div>
              ))}
              {!risk.mitigations?.length ? (
                <p className="text-sm text-faint">
                  Nu există încă acțiuni de atenuare.
                </p>
              ) : null}
            </div>
            <div className="mt-4 flex gap-2">
              <Field label="Atenuare nouă" className="flex-1">
                <Input
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="ex. Confirmă furnizorul de rezervă"
                />
              </Field>
              <Button
                className="mt-6"
                disabled={busy || !writable || !title.trim()}
                onClick={() => void addMitigation()}
              >
                <Plus className="size-4" /> Adaugă
              </Button>
            </div>
          </section>
          <section className="rounded-xl border border-line bg-surface p-5">
            <h2 className="font-semibold text-ink">Descriere și evidență</h2>
            <p className="mt-2 text-sm leading-relaxed text-muted">
              {risk.description || "Fără descriere."}
            </p>
            <div className="mt-3 flex gap-2">
              <Badge variant="neutral">versiunea {risk.version}</Badge>
              <Badge variant="neutral">
                actualizat {new Date(risk.updatedAt).toLocaleString("ro-RO")}
              </Badge>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={busy || !writable || risk.status === "mitigating"}
                onClick={() => void transition("START_MITIGATION")}
              >
                Începe atenuarea
              </Button>
              <Button
                size="sm"
                disabled={busy || !writable || risk.status === "resolved"}
                onClick={() => void transition("RESOLVE")}
              >
                Marchează rezolvat
              </Button>
            </div>
          </section>
          <Modal
            open={assessmentOpen}
            onClose={() => setAssessmentOpen(false)}
            title="Reevaluează riscul"
            description="Scorul este recalculat server-side din probabilitate × impact."
            footer={
              <>
                <Button
                  variant="ghost"
                  onClick={() => setAssessmentOpen(false)}
                >
                  Renunță
                </Button>
                <Button disabled={busy} onClick={() => void assess()}>
                  Salvează evaluarea
                </Button>
              </>
            }
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Probabilitate (1–5)">
                <Input
                  type="number"
                  min={1}
                  max={5}
                  value={probability}
                  onChange={(event) =>
                    setProbability(Number(event.target.value))
                  }
                />
              </Field>
              <Field label="Impact (1–5)">
                <Input
                  type="number"
                  min={1}
                  max={5}
                  value={impact}
                  onChange={(event) => setImpact(Number(event.target.value))}
                />
              </Field>
              <Field label="Motiv" className="sm:col-span-2">
                <Textarea
                  value={assessmentReason}
                  onChange={(event) => setAssessmentReason(event.target.value)}
                  placeholder="Ce s-a schimbat față de evaluarea anterioară?"
                />
              </Field>
            </div>
          </Modal>
        </>
      ) : null}
    </div>
  );
}

function Card({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <p className="text-xs text-faint">{label}</p>
      <p className="mt-1 text-lg font-semibold capitalize text-ink">{value}</p>
    </div>
  );
}
