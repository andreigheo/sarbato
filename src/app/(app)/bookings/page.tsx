"use client";

import { calendarInputValues, zonedDateTimeToIso } from "@/lib/calendar-model";
import { useRouter } from "next/navigation";
import * as React from "react";
import { CalendarClock, FileSignature, XCircle } from "lucide-react";
import { formatRON } from "@/lib/utils";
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
  Card,
  CardContent,
  ConfirmDialog,
  Drawer,
  EmptyState,
  Field,
  Input,
  PageHeader,
  useToast,
} from "@/components/ui";

export default function BookingsPage() {
  const { currentWorkspace, demoMode, bootstrap } = useWorkspace();
  const zone = bootstrap?.workspace.timezone ?? "Europe/Bucharest";
  function local(value: unknown) {
    const { date, time } = calendarInputValues(String(value), zone);
    return date + "T" + time;
  }
  function iso(value: string) {
    return zonedDateTimeToIso(value.slice(0, 10), value.slice(11), zone);
  }
  const router = useRouter();
  const { toast } = useToast();
  const [items, setItems] = React.useState<OperationResource[]>([]);
  const [selected, setSelected] = React.useState<OperationResource | null>(
    null,
  );
  const [cancel, setCancel] = React.useState(false);
  const [dates, setDates] = React.useState({ start: "", end: "" });
  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) return setItems([]);
    try {
      setItems(
        (await weddingOsApi.commercialBookings(currentWorkspace.id)).items,
      );
    } catch (error) {
      toast({
        title: "Booking-urile nu au putut fi încărcate",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }, [currentWorkspace, demoMode, toast]);
  useDeferredLoad(load);

  const transition = async (item: OperationResource, action: string) => {
    if (!currentWorkspace) return;
    try {
      await weddingOsApi.transitionBooking(
        currentWorkspace.id,
        item.id,
        item.version,
        action,
        action === "CANCEL" ? "Anulat de utilizator" : undefined,
      );
      await load();
      setSelected(null);
      toast({ title: "Rezervare actualizată", variant: "success" });
    } catch (error) {
      toast({
        title: "Booking-ul nu a fost actualizat",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };
  const saveDates = async () => {
    if (!currentWorkspace || !selected) return;
    try {
      const updated = await weddingOsApi.updateCommercialBooking(
        currentWorkspace.id,
        selected.id,
        selected.version,
        {
          serviceStartAt: dates.start ? iso(dates.start) : null,
          serviceEndAt: dates.end ? iso(dates.end) : null,
        },
      );
      setSelected(updated);
      await load();
      toast({ title: "Programarea a fost salvată", variant: "success" });
    } catch (error) {
      toast({
        title: "Programarea nu a fost salvată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader
        title="Rezervări"
        description="Serviciile confirmate, programările și contractele lor, într-un singur loc."
      />
      {items.length === 0 ? (
        <EmptyState
          icon={CalendarClock}
          title="Nicio rezervare"
          description="Acceptă o ofertă pentru a crea rezervarea, contractul și poziția din buget."
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <Card
              key={item.id}
              data-result-id={item.id}
              interactive
              onClick={() => {
                setSelected(item);
                setDates({
                  start: item.serviceStartAt ? local(item.serviceStartAt) : "",
                  end: item.serviceEndAt ? local(item.serviceEndAt) : "",
                });
              }}
            >
              <CardContent className="p-4">
                <div className="flex justify-between gap-3">
                  <p className="font-semibold text-ink">{String(item.title)}</p>
                  <Badge
                    variant={
                      item.status === "COMPLETED"
                        ? "success"
                        : item.status === "CANCELLED"
                          ? "danger"
                          : "brand"
                    }
                    dot
                  >
                    {label(String(item.status))}
                  </Badge>
                </div>
                <p className="mt-3 text-lg font-semibold text-ink">
                  {formatRON(Number(item.totalMinor ?? 0) / 100)}
                </p>
                <p className="text-xs text-muted">
                  Plătit: {formatRON(Number(item.paidTotalMinor ?? 0) / 100)} ·
                  restant:{" "}
                  {formatRON(Number(item.outstandingTotalMinor ?? 0) / 100)}
                </p>
                <p className="mt-2 text-xs text-faint">
                  {Array.isArray(item.items) ? item.items.length : 0} servicii ·{" "}
                  {Array.isArray(item.milestones) ? item.milestones.length : 0}{" "}
                  repere
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      <Drawer
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected ? String(selected.title) : undefined}
        description={
          selected
            ? `${label(String(selected.status))} · versiunea ${selected.version}`
            : undefined
        }
      >
        {selected ? (
          <div className="space-y-4 p-5">
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Început serviciu">
                <Input
                  type="datetime-local"
                  value={dates.start}
                  onChange={(event) =>
                    setDates({ ...dates, start: event.target.value })
                  }
                />
              </Field>
              <Field label="Sfârșit serviciu">
                <Input
                  type="datetime-local"
                  value={dates.end}
                  onChange={(event) =>
                    setDates({ ...dates, end: event.target.value })
                  }
                />
              </Field>
            </div>
            <Button
              size="sm"
              disabled={
                !bootstrap?.membership.capabilities.includes("booking.write") ||
                ["CANCELLED", "ARCHIVED", "COMPLETED"].includes(
                  String(selected.status),
                )
              }
              onClick={() => void saveDates()}
            >
              Salvează programarea
            </Button>
            <div className="flex flex-wrap gap-2">
              {bootstrap?.membership.capabilities.includes(
                "booking.transition",
              ) &&
              ["PENDING_CONTRACT", "CONFIRMED", "DISPUTED"].includes(
                String(selected.status),
              ) ? (
                <Button
                  variant="destructive-outline"
                  onClick={() => setCancel(true)}
                >
                  <XCircle className="size-4" />
                  Anulează
                </Button>
              ) : null}
              {selected.contract ? (
                <Button
                  variant="outline"
                  onClick={() =>
                    router.push(
                      `/contracts?contract=${String(record(selected.contract).id)}`,
                    )
                  }
                >
                  <FileSignature className="size-4" />
                  Contract
                </Button>
              ) : null}
            </div>
            <p className="text-xs text-muted">
              Orele sunt în fusul evenimentului · {zone}
            </p>
            {[
              ...(Array.isArray(selected.items) ? selected.items : []),
              ...(Array.isArray(selected.milestones)
                ? selected.milestones
                : []),
            ].map((row) => (
              <p key={row.id} className="rounded-lg bg-subtle p-3 text-sm">
                {String(row.name ?? row.title ?? "Serviciu")}{" "}
                {String(row.description ?? "")}
              </p>
            ))}
          </div>
        ) : null}
      </Drawer>
      <ConfirmDialog
        open={cancel && !!selected}
        onClose={() => setCancel(false)}
        onConfirm={() => {
          setCancel(false);
          if (selected) void transition(selected, "CANCEL");
        }}
        title="Anulezi rezervarea?"
        description={
          selected
            ? `Contract · ${selected.contract ? label(String(record(selected.contract).status)) : "fără contract"}. Avans prevăzut · ${formatRON(Number(selected.depositMinor ?? 0) / 100)}. Plăți înregistrate · ${formatRON(Number(selected.paidTotalMinor ?? 0) / 100)}. Se eliberează data și angajamentul bugetar. Scadențele viitoare neachitate se anulează. Contractul și plățile rămân în evidență. Nu se restituie bani automat.`
            : ""
        }
        confirmLabel="Anulează rezervarea"
        destructive
      />
    </div>
  );
}
function label(value: string) {
  return (
    (
      {
        PENDING_CONTRACT: "Așteaptă contractul",
        CONFIRMED: "Confirmată",
        CANCELLED: "Anulată",
        COMPLETED: "Finalizată",
        IN_PROGRESS: "În desfășurare",
        DISPUTED: "În dispută",
        ARCHIVED: "Arhivată",
        DRAFT: "Ciornă",
        ACKNOWLEDGED: "Acceptat de ambele părți",
        IN_REVIEW: "În analiză",
        CHANGES_REQUESTED: "Modificări cerute",
        READY_FOR_ACKNOWLEDGEMENT: "Așteaptă confirmarea",
        UNDER_REVIEW: "În analiză",
      } as Record<string, string>
    )[value] ?? value.toLowerCase().replaceAll("_", " ")
  );
}
function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}
