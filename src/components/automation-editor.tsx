"use client";
import { useState } from "react";
import {
  Button,
  Field,
  Input,
  Select,
  Modal,
  Textarea,
  useToast,
} from "@/components/ui";
import { weddingOsApi as api, apiErrorMessage } from "@/lib/api/client";

export const triggers: Record<string, string> = {
  MANUAL: "Manual",
  TASK_OVERDUE: "Sarcină întârziată",
  RISK_LEVEL_CHANGED: "Nivel de risc schimbat",
  MILESTONE_APPROACHING: "Reper în următoarele 7 zile",
};
export const actions: Record<string, string> = {
  CREATE_NOTIFICATION: "Notificare",
  CREATE_TASK: "Sarcină",
  CREATE_RISK: "Risc",
  CREATE_CALENDAR_EVENT: "Eveniment peste 24 h",
};
export const fields: Record<string, string> = {
  priority: "Prioritate",
  riskLevel: "Nivel",
  status: "Stare",
  category: "Categorie",
  daysUntilDue: "Zile până la termen",
};
const choices: Record<string, string[]> = {
  MANUAL: [],
  TASK_OVERDUE: ["priority", "status", "category", "daysUntilDue"],
  RISK_LEVEL_CHANGED: ["riskLevel", "category", "status"],
  MILESTONE_APPROACHING: ["daysUntilDue", "status"],
};
export const ops: Record<string, string> = {
  eq: "este",
  neq: "diferă de",
  in: "este în lista",
  gte: "≥",
  lte: "≤",
};
type Condition = { field: string; operator: string; value: string };
export function AutomationEditor({
  workspaceId,
  close,
  saved,
}: {
  workspaceId: string;
  close: () => void;
  saved: () => Promise<void>;
}) {
  const [name, setName] = useState(""),
    [description, setDescription] = useState(""),
    [triggerType, setTrigger] = useState("TASK_OVERDUE"),
    [conditions, setConditions] = useState<Condition[]>([]),
    [steps, setSteps] = useState([{ type: "CREATE_NOTIFICATION", title: "" }]),
    [approval, setApproval] = useState(true),
    [busy, setBusy] = useState(false);
  const { toast } = useToast();
  const forced = steps.some((s) => s.type !== "CREATE_NOTIFICATION");
  const options = choices[triggerType] ?? [];
  const normalized = conditions.map((c) => {
    const value = c.value.trim();
    const parse = (v: string) =>
      c.field === "category" && triggerType === "TASK_OVERDUE"
        ? v.trim()
        : v.trim().toUpperCase();
    return {
      ...c,
      value:
        c.field === "daysUntilDue"
          ? Number(value)
          : c.operator === "in"
            ? value.split(",").map(parse).filter(Boolean)
            : parse(value),
    };
  });
  const valid =
    name.trim().length >= 2 &&
    conditions.every(
      (c, i) =>
        c.value.trim() &&
        (c.field !== "daysUntilDue" || Number.isInteger(Number(c.value))) &&
        (c.operator !== "in" || (normalized[i]?.value as string[]).length),
    ) &&
    steps.every((x) => !x.title.trim() || x.title.trim().length >= 2);
  async function submit() {
    if (!valid || busy) return;
    setBusy(true);
    try {
      await api.createAutomationRule(workspaceId, {
        name: name.trim(),
        description: description.trim() || undefined,
        triggerType,
        triggerConfiguration: {},
        conditions: normalized,
        requiresApproval: forced || approval,
        actions: steps.map((s, position) => ({
          type: s.type,
          configuration: { title: s.title.trim() || name.trim() },
          position,
        })),
      });
      toast({ title: "Ciornă salvată", variant: "success" });
      close();
      await saved();
    } catch (e) {
      setBusy(false);
      toast({
        title: "Regula nu a fost salvată",
        description: apiErrorMessage(e),
        variant: "error",
      });
    }
  }
  return (
    <Modal
      open
      onClose={() => {
        if (!busy) close();
      }}
      title="Automatizare nouă"
      size="lg"
      footer={
        <>
          <Button variant="ghost" disabled={busy} onClick={close}>
            Renunță
          </Button>
          <Button disabled={!valid || busy} onClick={() => void submit()}>
            Salvează ciorna
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <Field label="Numele regulii" required>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={180}
          />
        </Field>
        <Field label="Descriere">
          <Textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={2000}
          />
        </Field>
        <Field label="Declanșator">
          <Select
            value={triggerType}
            onChange={(e) => {
              setTrigger(e.target.value);
              setConditions([]);
            }}
          >
            {Object.entries(triggers).map(([v, label]) => (
              <option key={v} value={v}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        {options.length > 0 && (
          <div className="space-y-3">
            <h3 className="font-semibold">Condiții</h3>
            <p className="text-sm text-muted">
              Toate condițiile trebuie îndeplinite la schimbarea datelor. Regula
              se verifică la evenimente, fără verificări periodice.
            </p>
            {conditions.map((c, i) => {
              const change = (v: Condition) =>
                setConditions(conditions.map((row, j) => (i === j ? v : row)));
              return (
                <div
                  className="grid gap-2 rounded-lg bg-subtle p-3 sm:grid-cols-3"
                  key={i}
                >
                  <Field label={"Câmp " + (i + 1)}>
                    <Select
                      value={c.field}
                      onChange={(e) =>
                        change({
                          field: e.target.value,
                          operator: "eq",
                          value: "",
                        })
                      }
                    >
                      {options.map((v) => (
                        <option key={v} value={v}>
                          {fields[v]}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <Field label={"Operator " + (i + 1)}>
                    <Select
                      value={c.operator}
                      onChange={(e) =>
                        change({ ...c, operator: e.target.value })
                      }
                    >
                      {(c.field === "daysUntilDue"
                        ? ["eq", "neq", "gte", "lte"]
                        : ["eq", "neq", "in"]
                      ).map((v) => (
                        <option key={v} value={v}>
                          {ops[v]}
                        </option>
                      ))}
                    </Select>
                  </Field>
                  <Field label={"Valoare " + (i + 1)}>
                    <Input
                      value={c.value}
                      type={c.field === "daysUntilDue" ? "number" : "text"}
                      onChange={(e) => change({ ...c, value: e.target.value })}
                      placeholder={
                        c.field === "riskLevel"
                          ? "HIGH"
                          : c.field === "priority"
                            ? "URGENT"
                            : c.field === "status"
                              ? "OPEN"
                              : c.field === "category"
                                ? "planning"
                                : "0"
                      }
                    />
                  </Field>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      setConditions(conditions.filter((_, j) => i !== j))
                    }
                  >
                    Elimină condiția {i + 1}
                  </Button>
                </div>
              );
            })}
            {conditions.length > 0 && (
              <p className="text-xs text-muted">
                Folosește codurile din sistem. Pentru liste separă valorile prin
                virgulă. Nivelurile de risc sunt LOW, MEDIUM, HIGH și CRITICAL.
              </p>
            )}
            <Button
              variant="outline"
              size="sm"
              disabled={conditions.length >= 20}
              onClick={() =>
                setConditions([
                  ...conditions,
                  { field: options[0]!, operator: "eq", value: "" },
                ])
              }
            >
              Adaugă condiție
            </Button>
          </div>
        )}
        <h3 className="font-semibold">Acțiuni în ordine</h3>
        {steps.map((a, i) => (
          <div className="grid gap-2 sm:grid-cols-2" key={i}>
            <Field label={"Acțiunea " + (i + 1)}>
              <Select
                value={a.type}
                onChange={(e) =>
                  setSteps(
                    steps.map((s, j) =>
                      i === j ? { ...s, type: e.target.value } : s,
                    ),
                  )
                }
              >
                {Object.entries(actions).map(([v, label]) => (
                  <option key={v} value={v}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label={"Titlul acțiunii " + (i + 1)}>
              <Input
                maxLength={180}
                placeholder={name || "Numele regulii"}
                value={a.title}
                onChange={(e) =>
                  setSteps(
                    steps.map((s, j) =>
                      i === j ? { ...s, title: e.target.value } : s,
                    ),
                  )
                }
              />
            </Field>
            {steps.length > 1 && (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setSteps(steps.filter((_, j) => i !== j))}
              >
                Elimină acțiunea {i + 1}
              </Button>
            )}
          </div>
        ))}
        <Button
          size="sm"
          variant="outline"
          disabled={steps.length >= 20}
          onClick={() =>
            setSteps([...steps, { type: "CREATE_TASK", title: "" }])
          }
        >
          Adaugă acțiune
        </Button>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={forced || approval}
            disabled={forced}
            onChange={(e) => setApproval(e.target.checked)}
          />
          Cere aprobarea fiecărei execuții
        </label>
        <p className="text-sm text-muted">
          Un membru cu drept de aprobare decide înainte de execuție. Doar
          regulile care trimit exclusiv notificări pot rula fără aprobare.
        </p>
      </div>
    </Modal>
  );
}
