"use client";

import * as React from "react";
import { collectPages } from "@/lib/api/collect-pages";
import { useSearchParams } from "next/navigation";
import { Eye, FileText, Plus, Send } from "lucide-react";

import {
  apiErrorMessage,
  weddingOsApi,
  type OperationResource,
} from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";
import { useDeferredLoad } from "@/lib/hooks/use-deferred-load";
import {
  Badge,
  Button,
  Drawer,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  Select,
  Table,
  Textarea,
  TBody,
  TD,
  TH,
  THead,
  TR,
  useToast,
} from "@/components/ui";

import { calendarDayKey, zonedDateTimeToIso } from "@/lib/calendar-model";
import { vendorCategories as categories } from "@weddingos/contracts";
function rows(value: unknown): OperationResource[] {
  return Array.isArray(value) ? value : [];
}
const emptyForm = {
  title: "",
  category: "OTHER",
  description: "",
  eventDate: "",
  guestCount: "",
  budget: "",
  deadline: "",
  vendorId: "",
  otherIds: [] as string[],
  serviceId: "",
  requirements: [] as OperationResource[],
  questions: [] as OperationResource[],
  location: {} as unknown,
};

export default function RequestsPage() {
  const searchParams = useSearchParams();
  const { currentWorkspace, bootstrap, demoMode } = useWorkspace();
  const { toast } = useToast();
  const [rfqs, setRfqs] = React.useState<OperationResource[]>([]);
  const [vendors, setVendors] = React.useState<OperationResource[]>([]);
  const [detail, setDetail] = React.useState<OperationResource | null>(null);
  const [editing, setEditing] = React.useState<OperationResource | null>(null);
  const [open, setOpen] = React.useState(Boolean(searchParams.get("vendor")));
  const [saving, setSaving] = React.useState(false);
  const zone = bootstrap?.workspace.timezone ?? "Europe/Bucharest";
  const [form, setForm] = React.useState({
    ...emptyForm,
    vendorId: searchParams.get("vendor") ?? "",
    serviceId: searchParams.get("service") ?? "",
    category: searchParams.get("category") ?? "OTHER",
  });
  const services = rows(
    vendors.find((v) => v.vendorOrganizationId === form.vendorId)?.services,
  );
  const service = services.find((v) => v.id === form.serviceId);
  const selectedIds = [form.vendorId, ...form.otherIds].filter(Boolean);
  const capabilities = bootstrap?.membership.capabilities ?? [];
  const canWrite = capabilities.includes("rfq.write");
  const canSend = capabilities.includes("rfq.send");

  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) return setRfqs([]);
    try {
      const [rows, marketplace] = await Promise.all([
        collectPages((cursor) =>
          weddingOsApi.rfqs(currentWorkspace.id, { cursor }),
        ),
        collectPages((cursor) =>
          weddingOsApi.marketplaceVendors({ cursor, limit: 50 }),
        ),
      ]);
      setRfqs(rows);
      setVendors(marketplace);
    } catch (error) {
      toast({
        title: "Cererile nu au putut fi încărcate",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }, [currentWorkspace, demoMode, toast]);
  useDeferredLoad(load);

  const openNew = () => {
    setEditing(null);
    setForm(emptyForm);
    setOpen(true);
  };

  const openEdit = (rfq: OperationResource, duplicate = false) => {
    const recipient = Array.isArray(rfq.recipients)
      ? (rfq.recipients[0] as Record<string, unknown> | undefined)
      : undefined;
    setEditing(duplicate ? null : rfq);
    setForm({
      title: (duplicate ? "Copie · " : "") + String(rfq.title ?? ""),
      serviceId: String(
        rows(rfq.requirements).find((row) => row.type === "VENDOR_SERVICE")
          ?.value ?? "",
      ),
      requirements: rows(rfq.requirements).filter(
        (row) => row.type !== "VENDOR_SERVICE",
      ),
      questions: rows(rfq.questions),
      location: rfq.locationSnapshot ?? {},
      otherIds: rows(rfq.recipients)
        .slice(1)
        .map((row) => String(row.vendorOrganizationId)),
      category: String(rfq.category ?? "OTHER"),
      description: String(rfq.description ?? ""),
      eventDate: rfq.eventDate ? String(rfq.eventDate).slice(0, 10) : "",
      guestCount: rfq.guestCount ? String(rfq.guestCount) : "",
      budget:
        rfq.budgetRangeMaxMinor != null
          ? String(Number(rfq.budgetRangeMaxMinor) / 100)
          : "",
      deadline:
        !duplicate && rfq.responseDeadline
          ? calendarDayKey(String(rfq.responseDeadline), zone)
          : "",
      vendorId: String(recipient?.vendorOrganizationId ?? ""),
    });
    setDetail(null);
    setOpen(true);
  };

  const submit = async (send: boolean) => {
    if (!currentWorkspace || demoMode) return;
    setSaving(true);
    let persisted = false;
    try {
      const input = {
        title: form.title,
        category: form.category,
        description: form.description,
        eventDate: form.eventDate || null,
        guestCount: form.guestCount ? Number(form.guestCount) : null,
        locationSnapshot: form.location,
        vendorOrganizationIds: selectedIds,
        budgetRangeMaxMinor: form.budget
          ? Math.round(Number(form.budget) * 100)
          : null,
        currency: bootstrap?.workspace.currency ?? "RON",
        responseDeadline: zonedDateTimeToIso(form.deadline, "18:00", zone),
        requirements: [
          ...form.requirements,
          ...(service
            ? [
                {
                  type: "VENDOR_SERVICE",
                  label: String(service.name),
                  value: service.id,
                  required: true,
                  position: form.requirements.length,
                },
              ]
            : []),
        ],
        questions: form.questions,
      };
      const created = editing
        ? await weddingOsApi.updateRfq(
            currentWorkspace.id,
            editing.id,
            editing.version,
            input,
          )
        : await weddingOsApi.createRfq(currentWorkspace.id, input);
      persisted = true;
      setEditing(created);
      if (send) {
        const preview = (await weddingOsApi.rfqRecipientPreview(
          currentWorkspace.id,
          created.id,
        )) as { canSend?: boolean; items?: unknown[] };
        if (!preview.canSend)
          throw new Error(
            "Furnizorul selectat nu mai este publicat sau nu poate primi cererea.",
          );
        const ready =
          created.status === "READY"
            ? created
            : await weddingOsApi.transitionRfq(
                currentWorkspace.id,
                created.id,
                created.version,
                "MARK_READY",
              );
        setEditing(ready);
        await weddingOsApi.transitionRfq(
          currentWorkspace.id,
          created.id,
          ready.version,
          "SEND",
        );
      }
      setOpen(false);
      setEditing(null);
      setForm(emptyForm);
      await load();
      toast({
        title: send
          ? "Cerere pusă în coadă"
          : editing
            ? "Ciornă actualizată"
            : "Ciornă salvată",
        description: send
          ? "Destinatarul a fost verificat înainte de trimitere, iar livrarea se procesează asincron."
          : "Cererea persistă și poate fi completată ulterior.",
        variant: "success",
      });
    } catch (error) {
      if (persisted) await load();
      toast({
        title: persisted
          ? "Cererea a rămas salvată ca ciornă"
          : "Cererea nu a fost salvată",
        description: apiErrorMessage(error),
        variant: persisted ? "warning" : "error",
      });
    } finally {
      setSaving(false);
    }
  };

  const close = async (rfq: OperationResource) => {
    if (!currentWorkspace) return;
    try {
      await weddingOsApi.transitionRfq(
        currentWorkspace.id,
        rfq.id,
        rfq.version,
        "CLOSE",
      );
      await load();
      setDetail(null);
      toast({ title: "Cerere închisă", variant: "success" });
    } catch (error) {
      toast({
        title: "Cererea nu a fost închisă",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader
        title="Cereri de ofertă"
        description="Brief-uri persistente, destinatari publicați și livrare asincronă urmărită."
        actions={
          <>
            <Button
              size="sm"
              disabled={!canWrite || demoMode}
              onClick={openNew}
            >
              <Plus className="size-4" />
              Cerere nouă
            </Button>
          </>
        }
      />
      {rfqs.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="Nicio cerere de ofertă"
          description="Creează un brief, salvează-l ca draft sau trimite-l unui furnizor publicat."
          action={
            canWrite && !demoMode
              ? {
                  label: "Creează cererea",
                  onClick: openNew,
                  icon: <Plus className="size-4" />,
                }
              : undefined
          }
        />
      ) : (
        <Table minWidth="760px">
          <THead>
            <TR>
              <TH>Cerere</TH>
              <TH>Categorie</TH>
              <TH>Termen</TH>
              <TH>Destinatari</TH>
              <TH>Stare</TH>
              <TH />
            </TR>
          </THead>
          <TBody>
            {rfqs.map((rfq) => (
              <TR
                key={rfq.id}
                data-result-id={rfq.id}
                onClick={() => setDetail(rfq)}
              >
                <TD className="font-medium">{String(rfq.title)}</TD>
                <TD>
                  <Badge variant="neutral">{label(String(rfq.category))}</Badge>
                </TD>
                <TD>
                  {new Date(String(rfq.responseDeadline)).toLocaleString(
                    "ro-RO",
                    { timeZone: zone, dateStyle: "medium", timeStyle: "short" },
                  )}
                </TD>
                <TD>
                  {Array.isArray(rfq.recipients) ? rfq.recipients.length : 0}
                </TD>
                <TD>
                  <Badge
                    variant={
                      rfq.status === "SENT"
                        ? "success"
                        : rfq.status === "DRAFT"
                          ? "neutral"
                          : "info"
                    }
                    dot
                  >
                    {label(String(rfq.status))}
                  </Badge>
                </TD>
                <TD>
                  <Button variant="ghost" size="icon-sm" aria-label="Vezi">
                    <Eye className="size-4" />
                  </Button>
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      )}
      <Drawer
        open={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail ? String(detail.title) : undefined}
        description={
          detail
            ? `${label(String(detail.category))} · versiunea ${detail.version}`
            : undefined
        }
      >
        {detail ? (
          <div className="space-y-4 p-5">
            <p className="whitespace-pre-wrap text-sm text-muted">
              {String(detail.description)}
            </p>
            <div className="grid grid-cols-2 gap-3 rounded-lg bg-subtle p-3 text-sm">
              <div>
                <p className="text-xs text-muted">Buget maxim</p>
                <p className="font-medium text-ink">
                  {detail.budgetRangeMaxMinor
                    ? `${Number(detail.budgetRangeMaxMinor) / 100} ${String(detail.currency)}`
                    : "Nespecificat"}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted">Invitați estimați</p>
                <p className="font-medium text-ink">
                  {String(detail.guestCount ?? "Nespecificat")}
                </p>
              </div>
            </div>
            <div>
              <p className="text-xs font-medium text-muted">
                Cerințe și întrebări
              </p>
              {rows(detail.requirements).map((row) => (
                <p key={row.id}>{String(row.label)}</p>
              ))}
              {rows(detail.questions).map((row) => (
                <p key={row.id}>{String(row.question)}</p>
              ))}
              <p className="mt-3 text-xs text-muted">Destinatari</p>
              {rows(detail.recipients).map((row) => (
                <p key={row.id}>
                  {String(
                    vendors.find(
                      (v) =>
                        v.vendorOrganizationId === row.vendorOrganizationId,
                    )?.headline ?? "Furnizor indisponibil",
                  )}{" "}
                  · {label(String(row.status))}
                </p>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              {["READY", "DRAFT"].includes(String(detail.status)) &&
              canWrite ? (
                <Button variant="outline" onClick={() => openEdit(detail)}>
                  Editează ciorna
                </Button>
              ) : null}
              {["SENT", "PARTIALLY_RESPONDED", "RESPONDED"].includes(
                String(detail.status),
              ) && canSend ? (
                <Button
                  variant="destructive-outline"
                  onClick={() => void close(detail)}
                >
                  Închide cererea
                </Button>
              ) : null}
              {canWrite ? (
                <Button
                  variant="outline"
                  onClick={() => openEdit(detail, true)}
                >
                  Duplică cererea
                </Button>
              ) : null}
            </div>
          </div>
        ) : null}
      </Drawer>
      <Modal
        open={open}
        onClose={() => {
          setOpen(false);
          setEditing(null);
        }}
        title={editing ? "Editează cererea de ofertă" : "Cerere de ofertă nouă"}
        description="Un serviciu specific se solicită unui singur furnizor. Pentru mai mulți destinatari alege un brief comun."
        size="xl"
        footer={
          <>
            <Button
              variant="ghost"
              onClick={() => {
                setOpen(false);
                setEditing(null);
              }}
            >
              Renunță
            </Button>
            <Button
              variant="outline"
              disabled={
                !canWrite ||
                saving ||
                !form.title ||
                !form.description ||
                !form.deadline ||
                Boolean(form.serviceId && !service)
              }
              onClick={() => void submit(false)}
            >
              Salvează ciorna
            </Button>
            <Button
              disabled={
                !canSend ||
                saving ||
                !form.title ||
                !form.description ||
                !form.deadline ||
                !form.vendorId ||
                !canWrite ||
                Boolean(form.serviceId && !service)
              }
              onClick={() => void submit(true)}
            >
              <Send className="size-4" />
              Verifică și trimite
            </Button>
          </>
        }
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Titlu" required>
            <Input
              value={form.title}
              onChange={(event) =>
                setForm({ ...form, title: event.target.value })
              }
            />
          </Field>
          <Field label="Categorie" required>
            <Select
              value={form.category}
              onChange={(event) =>
                setForm({ ...form, category: event.target.value })
              }
            >
              {categories.map((category) => (
                <option key={category} value={category}>
                  {label(category)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Data evenimentului">
            <Input
              type="date"
              value={form.eventDate}
              onChange={(event) =>
                setForm({ ...form, eventDate: event.target.value })
              }
            />
          </Field>
          <Field label="Număr invitați">
            <Input
              inputMode="numeric"
              value={form.guestCount}
              onChange={(event) =>
                setForm({ ...form, guestCount: event.target.value })
              }
            />
          </Field>
          <Field
            label={
              "Buget maxim (" + (bootstrap?.workspace.currency ?? "RON") + ")"
            }
          >
            <Input
              inputMode="numeric"
              value={form.budget}
              onChange={(event) =>
                setForm({ ...form, budget: event.target.value })
              }
            />
          </Field>
          <Field label={"Termen de răspuns · 18:00 " + zone} required>
            <Input
              type="date"
              value={form.deadline}
              onChange={(event) =>
                setForm({ ...form, deadline: event.target.value })
              }
            />
          </Field>
          <Field label="Furnizor publicat" className="sm:col-span-2">
            <Select
              value={form.vendorId}
              onChange={(event) =>
                setForm({
                  ...form,
                  vendorId: event.target.value,
                  serviceId: "",
                  otherIds: [],
                })
              }
            >
              <option value="">Selectează furnizorul</option>
              {vendors.map((vendor) => (
                <option
                  key={vendor.id}
                  value={String(vendor.vendorOrganizationId)}
                >
                  {String(vendor.headline)}
                </option>
              ))}
            </Select>
          </Field>
          {form.vendorId &&
          !form.otherIds.length &&
          (services.length || form.serviceId) ? (
            <Field label="Serviciu" className="sm:col-span-2">
              <Select
                value={form.serviceId}
                onChange={(e) =>
                  setForm({
                    ...form,
                    serviceId: e.target.value,
                    category: String(
                      services.find((x) => x.id === e.target.value)?.category ??
                        form.category,
                    ),
                  })
                }
              >
                <option value="">Brief comun</option>
                {form.serviceId && !service ? (
                  <option value={form.serviceId}>Serviciu indisponibil</option>
                ) : null}
                {services.map((row) => (
                  <option key={row.id} value={row.id}>
                    {String(row.name)}
                  </option>
                ))}
              </Select>
            </Field>
          ) : null}
          {form.vendorId && !form.serviceId ? (
            <div className="sm:col-span-2 space-y-2">
              <Field label="Adaugă destinatar">
                <Select
                  value=""
                  disabled={selectedIds.length >= 50}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      otherIds: [...form.otherIds, e.target.value],
                    })
                  }
                >
                  <option value="">Alege încă un furnizor</option>
                  {vendors
                    .filter(
                      (v) =>
                        !selectedIds.includes(String(v.vendorOrganizationId)),
                    )
                    .map((v) => (
                      <option key={v.id} value={String(v.vendorOrganizationId)}>
                        {String(v.headline)}
                      </option>
                    ))}
                </Select>
              </Field>
              {form.otherIds.map((id) => (
                <Button
                  key={id}
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    setForm({
                      ...form,
                      otherIds: form.otherIds.filter((x) => x !== id),
                    })
                  }
                >
                  {String(
                    vendors.find((v) => v.vendorOrganizationId === id)
                      ?.headline ?? "Indisponibil",
                  )}{" "}
                  ×
                </Button>
              ))}
            </div>
          ) : null}
          <Field label="Brief" required className="sm:col-span-2">
            <Textarea
              rows={6}
              value={form.description}
              onChange={(event) =>
                setForm({ ...form, description: event.target.value })
              }
            />
          </Field>
          <p className="sm:col-span-2 rounded-lg bg-subtle p-3 text-xs text-muted">
            Destinatarii primesc cererea separat, doar după verificare și
            trimitere.
          </p>
        </div>
      </Modal>
    </div>
  );
}

function label(value: string) {
  return (
    (
      {
        DRAFT: "Ciornă",
        READY: "Pregătită",
        SENT: "Trimisă",
        PENDING: "În așteptare",
        QUEUED: "În coadă",
        OPENED: "Deschisă",
        DECLINED: "Refuzată",
        RESPONDED: "Răspuns primit",
        PARTIALLY_RESPONDED: "Răspuns parțial",
        CLOSED: "Închisă",
        CANCELLED: "Anulată",
        FAILED: "Livrare eșuată",
        EXPIRED: "Expirată",
        PHOTOGRAPHY: "Fotografie",
        OTHER: "Altele",
      } as Record<string, string>
    )[value] ?? value.toLowerCase().replaceAll("_", " ")
  );
}
