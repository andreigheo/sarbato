"use client";
import Link from "next/link";
import { useState } from "react";
import {
  Button,
  Field,
  Input,
  Select,
  Textarea,
  useToast,
} from "@/components/ui";
import {
  apiErrorMessage,
  weddingOsApi,
  type OperationResource as Row,
} from "@/lib/api/client";
type Props = {
  section: string;
  history: Awaited<ReturnType<typeof weddingOsApi.platformHistory>> | null;
  reload: () => Promise<void>;
  authorize: (purpose: string) => Promise<boolean>;
  reason: (message: string) => Promise<string | null>;
};
const guides: Record<string, string> = {
  incidents:
    "Consultare. Responsabilul consemnează evoluția și rezolvarea în sistemul operațional.",
  security:
    "Consultare restricționată. Urmează procedura alertei și documentează investigația în sistemul de securitate.",
  providers:
    "Configurația citită din mediu. Conexiunea externă nu a fost verificată printr-o tranzacție reală.",
  restores:
    "Doar istoric. Echipa de operațiuni verifică integritatea copiei și aprobă ținta izolată prin API cu reconfirmare. Verifică rezultatul înainte de orice comutare.",
  releases:
    "Consultare. Verifică testele, scanările și copia de siguranță. Lansarea și revenirea se fac prin procedura de livrare. Versiunea de revenire nu este raportată aici.",
  privacy:
    "Simularea numără datele eligibile. Execuția poate șterge definitiv date. Verifică excepțiile și perioada de grație înainte de confirmare.",
  backups:
    "Programele controlează copiile viitoare. Vezi istoricul restaurărilor pentru dovada recuperării.",
  "feature-flags":
    "Modificările sunt limitate la mediul curent. Oprirea de urgență păstrează regulile pentru reactivare.",
};
const dependencies: Record<string, string> = {
  email: "Invitații și notificări",
  payment: "Plăți",
  signature: "Semnături",
  subscription: "Abonamente furnizori",
  payout: "Transferuri",
};
function Timeline({ history, id }: Pick<Props, "history"> & { id?: string }) {
  if (history && !history.canAudit)
    return <p>Rolul tău nu include acces la jurnal.</p>;
  const events = history?.items.filter((x) => !id || x.targetId === id);
  return (
    <ol className="space-y-2 break-words text-xs">
      {events?.length ? (
        events.map((x) => (
          <li key={x.id}>
            {new Date(String(x.createdAt)).toLocaleString("ro-RO")} ·{" "}
            {String(x.action)} · {String(x.outcome)} · {String(x.reason)}
            <br />
            Operator {String(x.actorUserId)} · Resursă {String(x.targetId)}
          </li>
        ))
      ) : (
        <li>Fără acțiuni vizibile în istoricul recent.</li>
      )}
    </ol>
  );
}
export function AdminTools(props: Props) {
  const { section, history } = props;
  return (
    <div className="mb-4 space-y-3 text-sm">
      {guides[section] && <p>{guides[section]}</p>}
      {section === "backups" && (
        <Link className="underline" href="/admin/restores">
          Rezultatele restaurărilor
        </Link>
      )}
      {history && (
        <>
          <details>
            <summary className="cursor-pointer">
              Istoric recent · {history.environment} · maximum 100 operații
            </summary>
            <Timeline history={history} />
          </details>
          {!history.permissions.length && (
            <p>Rolul tău permite doar consultarea.</p>
          )}
          <Editor {...props} />
        </>
      )}
    </div>
  );
}
const fields: Record<string, string> = {
  description: "Descriere",
  priority: "Prioritate",
  summary: "Rezumat",
  severity: "Severitate",
  ownerUserId: "Responsabil",
  assignedUserId: "Alocat",
  requesterUserId: "Solicitant",
  affectedServices: "Servicii afectate",
  startedAt: "Început",
  resolvedAt: "Rezolvare",
  closedAt: "Închidere",
  occurrenceCount: "Apariții",
  firstSeenAt: "Prima detecție",
  lastSeenAt: "Ultima detecție",
  runbookUrl: "Procedură",
  environment: "Mediu",
  checkedAt: "Citire configurație",
  publicationStatus: "Publicarea profilului",
  visibleActiveBookings: "Rezervări active vizibile",
  target: "Țintă",
  targetType: "Tip",
  targetId: "ID țintă",
  scheduledAt: "Programat",
  completedAt: "Finalizat",
  expiresAt: "Expiră",
  reason: "Motiv",
  errorRedacted: "Eroare",
  backupRunId: "Copie",
  releaseId: "Versiune",
  commitSha: "Commit",
  testEvidence: "Dovezi teste",
  securityScans: "Scanări",
  provenanceStatus: "Proveniență",
  backupVerificationId: "Verificarea copiei",
  mode: "Mod",
  candidateCount: "Eligibile",
  processedCount: "Procesate",
  heldCount: "Protejate",
  defaultValue: "Valoare implicită",
  killSwitch: "Oprire de urgență",
  rules: "Reguli",
  version: "Versiune",
};
export function Details(props: Props & { row: Row }) {
  const { row, history, section } = props;
  const [notes, set] = useState<Row[]>([]);
  const [error, fail] = useState("");
  return (
    <details
      className="mt-1 w-72 whitespace-normal text-left text-xs"
      onToggle={(e) => {
        if (e.currentTarget.open && section === "support")
          void weddingOsApi
            .platformCase(row.id)
            .then((x) => {
              set(x.notes as Row[]);
              fail("");
            })
            .catch((e) => fail(apiErrorMessage(e)));
      }}
    >
      <summary className="cursor-pointer text-brand">Detalii</summary>
      <div className="space-y-2 py-3 break-words">
        {section === "providers" && (
          <p>{dependencies[row.id]} · conexiune neverificată</p>
        )}
        {Object.entries(fields).map(([field, label]) =>
          row[field] != null ? (
            <p key={field}>
              <b>{label}</b>{" "}
              {typeof row[field] === "object"
                ? JSON.stringify(row[field])
                : String(row[field])}
            </p>
          ) : null,
        )}
        {error && <p role="alert">{error}</p>}
        {notes.map((n) => (
          <p key={n.id}>
            Notă · {String(n.createdAt)} · {String(n.body)}
          </p>
        ))}
        {history && <Timeline history={history} id={row.id} />}
        <Editor
          {...props}
          onNote={(note) => set((current) => [...current, note])}
        />
      </div>
    </details>
  );
}
function Editor({
  section,
  history,
  row,
  reload,
  authorize,
  reason,
  onNote,
}: Props & { row?: Row; onNote?: (note: Row) => void }) {
  const { toast } = useToast();
  const [busy, working] = useState(false);
  const can = (cap: string) => history?.permissions.includes("platform." + cap);
  const submit = async (
    path: string,
    data: Record<string, unknown>,
    impact: string,
    purpose?: string,
    patch = false,
  ) => {
    if (busy) return;
    working(true);
    try {
      const audit = impact ? await reason(impact) : null;
      if (impact && !audit) return;
      if (purpose && !(await authorize(purpose))) return;
      const result = await weddingOsApi.platformMutation(
        path,
        { ...data, ...(audit ? { reason: audit } : {}) },
        purpose,
        row?.version,
        patch,
      );
      if (path.endsWith("/notes")) onNote?.(result);
      toast({ title: "Operație înregistrată", variant: "success" });
      await reload();
    } catch (e) {
      toast({
        title: "Operație respinsă",
        description: apiErrorMessage(e),
        variant: "error",
      });
    } finally {
      working(false);
    }
  };
  function form(
    title: string,
    children: React.ReactNode,
    save: (values: Record<string, string>) => Promise<void>,
  ) {
    return (
      <details className="rounded-xl border border-border p-3">
        <summary className="cursor-pointer font-semibold">{title}</summary>
        <form
          className="mt-3 grid max-w-lg gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            void save(
              Object.fromEntries(new FormData(e.currentTarget)) as Record<
                string,
                string
              >,
            );
          }}
        >
          {children}
          <Button type="submit" disabled={busy}>
            {title}
          </Button>
        </form>
      </details>
    );
  }
  const input = (key: string, label: string, type = "text", min = 1) => (
    <Field label={label}>
      <Input
        required
        aria-label={label}
        name={key}
        type={type}
        min={min}
        defaultValue={String(row?.[key] ?? "")}
      />
    </Field>
  );
  const list = (name: string, label: string, options: string[]) => (
    <Field label={label}>
      <Select aria-label={label} name={name}>
        {options.map((o) => (
          <option key={o}>{o}</option>
        ))}
      </Select>
    </Field>
  );
  if (section === "support") {
    if (!row)
      return (
        can("support.write") &&
        form(
          "Caz nou",
          <>
            {input("subject", "Subiect")}
            <Textarea
              required
              name="description"
              aria-label="Descriere"
              placeholder="Descriere"
            />
            {list("type", "Categorie", [
              "OTHER",
              "ACCOUNT_ACCESS",
              "BILLING",
              "PRIVACY",
              "BUG",
              "SECURITY",
              "MARKETPLACE",
            ])}
            {list("priority", "Prioritate", [
              "NORMAL",
              "LOW",
              "HIGH",
              "URGENT",
            ])}
          </>,
          (v) => submit("support-cases", v, ""),
        )
      );
    if (row.status === "CLOSED") return null;
    const states = [
      ...(can("support.write")
        ? [
            "IN_PROGRESS",
            "TRIAGED",
            "WAITING_USER",
            "WAITING_PROVIDER",
            "RESOLVED",
          ]
        : []),
      ...(can("support.close") ? ["CLOSED"] : []),
    ];
    return (
      <>
        {can("support.write") &&
          form(
            "Adaugă notă",
            <Textarea required aria-label="Notă internă" name="body" />,
            (v) =>
              submit(
                "support-cases/" + row.id + "/notes",
                { body: v.body, private: true },
                "",
              ),
          )}
        {states.length > 0 &&
          form(
            "Schimbă starea",
            <>
              {list("status", "Stare nouă", states)}
              {list("assignment", "Responsabil", [
                "Păstrează",
                "Preiau eu",
                "Nealocat",
              ])}
            </>,
            (v) =>
              submit(
                "support-cases/" + row.id + "/transitions",
                {
                  status: v.status,
                  version: row.version,
                  assignedUserId:
                    v.assignment === "Preiau eu"
                      ? history?.userId
                      : v.assignment === "Nealocat"
                        ? null
                        : undefined,
                },
                String(row.subject) + " → " + v.status + " · " + v.assignment,
              ),
          )}
      </>
    );
  }
  if (section === "feature-flags" && can("feature_flag.write")) {
    const path = "feature-flags" + (row ? "/" + row.id : "");
    const toggle = row && (
      <Button
        size="sm"
        disabled={busy}
        onClick={() =>
          void submit(
            path,
            { killSwitch: !row.killSwitch },
            String(row.key) +
              (row.killSwitch
                ? " · restabilești regulile existente"
                : " · oprești pentru toate grupurile"),
            "GLOBAL_FEATURE_FLAG",
            true,
          )
        }
      >
        {row.killSwitch ? "Restabilește regulile" : "Oprire de urgență"}
      </Button>
    );
    if (row && row.valueType !== "BOOLEAN") return toggle;
    return (
      <>
        {toggle}
        {form(
          row ? "Editează regulile" : "Opțiune nouă",
          <>
            {!row && input("key", "Cheie")}
            {input("description", "Descriere")}
            {list("scope", "Aplicare", [
              "GLOBAL",
              "WORKSPACE",
              "VENDOR_ORGANIZATION",
              "USER",
            ])}
            <Input name="target" placeholder="ID pentru grup sau utilizator" />
            {list("value", "Valoare", ["Dezactivat", "Activat"])}
          </>,
          (v) => {
            const global = v.scope === "GLOBAL",
              value = v.value === "Activat";
            if (!global && !v.target.trim()) {
              toast({ title: "Completează ID-ul țintei", variant: "error" });
              return Promise.resolve();
            }
            return submit(
              path,
              {
                key: v.key,
                description: v.description,
                valueType: "BOOLEAN",
                defaultValue: global && value,
                rules: global
                  ? []
                  : [{ scope: v.scope, target: v.target.trim(), value }],
              },
              [
                history?.environment,
                row?.key ?? v.key,
                "Înlocuiești toate regulile",
                v.scope,
                global ? "toți" : v.target,
                v.value,
                global ? "" : "Restul vor avea opțiunea dezactivată",
                row?.killSwitch ? "Oprirea de urgență rămâne activă" : "",
              ].join(" · "),
              "GLOBAL_FEATURE_FLAG",
              !!row,
            );
          },
        )}
      </>
    );
  }
  if (section === "privacy") {
    if (!row)
      return (
        can("privacy.process") &&
        form(
          "Excepție nouă",
          <>
            {list("targetType", "Tip", [
              "USER",
              "WORKSPACE",
              "VENDOR_ORGANIZATION",
              "BOOKING",
              "CONTRACT",
              "PAYMENT",
              "PAYOUT",
              "DOCUMENT",
              "SUPPORT_CASE",
            ])}
            {input("targetId", "ID țintă")}
          </>,
          (v) =>
            submit(
              "legal-holds",
              v,
              "Blochezi ștergerea pentru " + v.targetType + " " + v.targetId,
            ),
        )
      );
    if (
      row.kind === "hold" &&
      row.status === "ACTIVE" &&
      can("privacy.override_hold")
    )
      return (
        <Button
          disabled={busy}
          onClick={() =>
            void submit(
              "legal-holds/" + row.id + "/release",
              { version: row.version },
              "Ridici protecția pentru " + row.targetId,
              "LEGAL_HOLD_RELEASE",
            )
          }
        >
          Ridică excepția
        </Button>
      );
    if (
      !can("privacy.process") ||
      ["CANCELLED", "COMPLETED", "REJECTED", "EXPIRED"].includes(
        String(row.status),
      )
    )
      return null;
    if (row.kind === "deletion")
      return (
        <Button
          disabled={busy || Date.parse(String(row.scheduledAt)) > Date.now()}
          variant="destructive-outline"
          onClick={() =>
            void submit(
              "deletion-requests/" + row.id + "/execute",
              { confirmation: "EXECUTE_DELETION" },
              "Ștergere definitivă · " + row.targetType + " " + row.targetId,
              "RETENTION_EXECUTION",
            )
          }
        >
          Execută ștergerea
        </Button>
      );
    if (row.kind === "request")
      return form(
        "Actualizează cererea",
        list("status", "Stare", [
          "VERIFYING",
          "VERIFIED",
          "IN_REVIEW",
          "PROCESSING",
          "AWAITING_INFORMATION",
          "COMPLETED",
          "REJECTED",
          "CANCELLED",
          "EXPIRED",
        ]),
        (v) =>
          submit(
            "data-subject-requests/" + row.id + "/transitions",
            { status: v.status, version: row.version },
            "Cererea " + row.id + " → " + v.status,
          ),
      );
  }
  if (section === "backups" && row?.cronExpression && can("release.approve"))
    return form(
      "Editează programul",
      <>
        {input("cronExpression", "Expresie cron")}
        {input("timezone", "Fus orar")}
        {input("retentionDays", "Zile de păstrare", "number", 2)}
        {input("minimumVerified", "Copii verificate", "number", 2)}
      </>,
      (v) =>
        submit(
          "backup-schedules/" + row.id,
          {
            ...v,
            version: row.version,
            retentionDays: Number(v.retentionDays),
            minimumVerified: Number(v.minimumVerified),
          },
          [
            v.cronExpression,
            v.timezone,
            v.retentionDays + " zile",
            v.minimumVerified + " copii",
          ].join(" · "),
          "BACKUP_POLICY_CHANGE",
          true,
        ),
    );
  return null;
}
