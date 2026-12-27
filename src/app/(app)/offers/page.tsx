"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Check, GitCompareArrows, MessageSquare, X } from "lucide-react";
function amount(minor: unknown, currency: unknown) {
  return (Number(minor ?? 0) / 100).toLocaleString("ro-RO", {
    style: "currency",
    currency: String(currency ?? "RON"),
  });
}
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
  PageHeader,
  SegmentedControl,
  Textarea,
  useToast,
} from "@/components/ui";

const tabs = [
  "ALL",
  "SUBMITTED",
  "UNDER_REVIEW",
  "REVISION_REQUESTED",
  "ACCEPTED",
  "REJECTED",
];

export default function OffersPage() {
  const router = useRouter();
  const { currentWorkspace, demoMode, bootstrap } = useWorkspace();
  const permissions = bootstrap?.membership.capabilities ?? [];
  const canReview = permissions.includes("offer.review");
  const negotiationRequest = React.useRef(0);
  const activeOffer = React.useRef("");
  const { toast } = useToast();
  const [offers, setOffers] = React.useState<OperationResource[]>([]);
  const [comparison, setComparison] = React.useState<OperationResource[]>([]);
  const [tab, setTab] = React.useState("ALL");
  const [detail, setDetail] = React.useState<OperationResource | null>(null);
  const [negotiationMessages, setNegotiationMessages] = React.useState<
    OperationResource[]
  >([]);
  const [negotiationLoading, setNegotiationLoading] = React.useState(false);
  const [message, setMessage] = React.useState("");
  const [confirm, setConfirm] = React.useState<"ACCEPT" | "REJECT" | null>(
    null,
  );

  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) return setOffers([]);
    try {
      setOffers((await weddingOsApi.offers(currentWorkspace.id)).items);
    } catch (error) {
      toast({
        title: "Ofertele nu au putut fi încărcate",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }, [currentWorkspace, demoMode, toast]);
  useDeferredLoad(load);

  const loadNegotiation = React.useCallback(
    async (offerId: string) => {
      if (!currentWorkspace) return;
      const token = ++negotiationRequest.current;
      setNegotiationLoading(true);
      try {
        const result = await weddingOsApi.negotiationMessages(
          currentWorkspace.id,
          offerId,
        );
        if (token === negotiationRequest.current)
          setNegotiationMessages(result.items);
      } catch (error) {
        if (token !== negotiationRequest.current) return;
        setNegotiationMessages([]);
        toast({
          title: "Negocierea nu a putut fi încărcată",
          description: apiErrorMessage(error),
          variant: "error",
        });
      } finally {
        if (token === negotiationRequest.current) setNegotiationLoading(false);
      }
    },
    [currentWorkspace, toast],
  );

  const openOffer = (offer: OperationResource) => {
    activeOffer.current = offer.id;
    setDetail(offer);
    setComparison([]);
    setMessage("");
    setNegotiationMessages([]);
    void loadNegotiation(offer.id);
  };

  const transition = async (
    offer: OperationResource,
    action: string,
    reason?: string,
  ) => {
    if (!currentWorkspace) return;
    try {
      const updated = await weddingOsApi.transitionOffer(
        currentWorkspace.id,
        offer.id,
        offer.version,
        action,
        reason,
      );
      await load();
      if (activeOffer.current !== offer.id) return;
      setDetail(updated.offer);
      setComparison([]);
      setMessage("");
      toast({
        title:
          action === "ACCEPT"
            ? "Oferta a fost acceptată"
            : "Oferta a fost actualizată",
        description:
          action === "ACCEPT"
            ? "Rezervarea, contractul și poziția bugetară au fost create."
            : undefined,
        variant: "success",
      });
    } catch (error) {
      toast({
        title: "Tranziția nu a reușit",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };
  const sendMessage = async () => {
    if (!currentWorkspace || !detail || !message.trim()) return;
    try {
      await weddingOsApi.sendNegotiationMessage(
        currentWorkspace.id,
        detail.id,
        { body: message },
      );
      setMessage("");
      if (activeOffer.current === detail.id) await loadNegotiation(detail.id);
      toast({ title: "Mesaj salvat în negociere", variant: "success" });
    } catch (error) {
      toast({
        title: "Mesajul nu a fost trimis",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };

  async function compare() {
    if (!currentWorkspace || !detail) return;
    try {
      const response = await weddingOsApi.offerComparison(
        currentWorkspace.id,
        String(detail.rfqId),
      );
      if (activeOffer.current === detail.id)
        setComparison(response.items as OperationResource[]);
    } catch (error) {
      toast({
        title: "Comparația nu a fost încărcată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }
  const filtered =
    tab === "ALL" ? offers : offers.filter((offer) => offer.status === tab);
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader
        title="Oferte"
        description="Compară propunerile furnizorilor, cere clarificări și confirmă alegerea potrivită."
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => router.push("/shortlists")}
          >
            <GitCompareArrows className="size-4" />
            Liste scurte
          </Button>
        }
      />
      <SegmentedControl
        ariaLabel="Filtrează ofertele după stare"
        value={tab}
        onChange={setTab}
        options={tabs.map((value) => ({
          value,
          label: (
            <>
              {label(value)}{" "}
              <Badge variant="neutral">
                {value === "ALL"
                  ? offers.length
                  : offers.filter((offer) => offer.status === value).length}
              </Badge>
            </>
          ),
        }))}
      />
      {filtered.length === 0 ? (
        <EmptyState
          icon={GitCompareArrows}
          title="Nicio ofertă în această stare"
          description="Ofertele trimise de furnizori apar aici cu prețurile calculate pe server."
          action={{
            label: "Vezi cererile",
            onClick: () => router.push("/requests"),
          }}
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {filtered.map((offer) => {
            const vendor = record(offer.vendor);
            return (
              <Card
                key={offer.id}
                data-result-id={offer.id}
                interactive
                onClick={() => openOffer(offer)}
              >
                <CardContent className="p-4">
                  <div className="flex justify-between gap-3">
                    <div>
                      <p className="font-semibold text-ink">
                        {String(vendor.headline ?? "Furnizor")}
                      </p>
                      <p className="text-xs text-faint">
                        versiunea{" "}
                        {String(
                          record(offer.currentVersion).versionNumber ??
                            offer.currentVersionNumber,
                        )}
                      </p>
                    </div>
                    <Badge
                      variant={
                        offer.status === "ACCEPTED"
                          ? "success"
                          : offer.status === "REJECTED"
                            ? "neutral"
                            : "brand"
                      }
                      dot
                    >
                      {label(String(offer.status))}
                    </Badge>
                  </div>
                  <p className="mt-3 text-xl font-semibold text-ink">
                    {amount(offer.totalMinor, offer.currency)}{" "}
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    {Array.isArray(offer.lineItems)
                      ? offer.lineItems.length
                      : 0}{" "}
                    linii · valabil până la{" "}
                    {offer.validUntil
                      ? new Date(String(offer.validUntil)).toLocaleDateString(
                          "ro-RO",
                        )
                      : "nespecificat"}
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
      <Drawer
        open={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={
          detail
            ? String(record(detail.vendor).headline ?? "Ofertă")
            : undefined
        }
        description={
          detail
            ? `${label(String(detail.status))} · versiunea ${detail.version}`
            : undefined
        }
        width="xl"
      >
        {detail ? (
          <div className="space-y-5 p-5">
            <div className="flex flex-wrap gap-2">
              {detail.status === "SUBMITTED" && canReview ? (
                <Button onClick={() => void transition(detail, "START_REVIEW")}>
                  Începe analiza
                </Button>
              ) : null}
              {["SUBMITTED", "UNDER_REVIEW", "REVISED"].includes(
                String(detail.status),
              ) ? (
                <>
                  <Button
                    variant="outline"
                    disabled={
                      !canReview || !permissions.includes("offer.reject")
                    }
                    onClick={() => setConfirm("REJECT")}
                  >
                    <X className="size-4" />
                    Refuză
                  </Button>
                  <Button
                    disabled={
                      !canReview || !permissions.includes("offer.accept")
                    }
                    onClick={() => setConfirm("ACCEPT")}
                  >
                    <Check className="size-4" />
                    Acceptă oferta
                  </Button>
                </>
              ) : null}
              <Button variant="outline" onClick={() => void compare()}>
                Compară ofertele cererii
              </Button>
            </div>
            {comparison.length && comparison[0].rfqId === detail.rfqId ? (
              <div className="overflow-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr>
                      <th>Criteriu</th>
                      {comparison.map((o) => (
                        <th className="min-w-40 p-2" key={o.id}>
                          {String(record(o.vendor).headline ?? "Furnizor")}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      "Total",
                      "Avans",
                      "Servicii incluse",
                      "Opțiuni excluse",
                      "Anulare",
                    ].map((name, i) => (
                      <tr className="border-t border-line" key={name}>
                        <th>{name}</th>
                        {comparison.map((o) => {
                          const version = record(o.currentVersion);
                          const lines = Array.isArray(o.lineItems)
                            ? o.lineItems
                            : [];
                          const deposit =
                            o.depositMinor ?? version.depositMinor;
                          return (
                            <td key={o.id} className="p-2 align-top">
                              {i === 0
                                ? amount(o.totalMinor, o.currency)
                                : i === 1
                                  ? deposit == null
                                    ? "Nespecificat"
                                    : amount(deposit, o.currency)
                                  : i === 4
                                    ? String(
                                        version.cancellationTerms ??
                                          "Nespecificat",
                                      )
                                    : lines
                                        .filter(
                                          (l) =>
                                            Boolean(
                                              l.optional && !l.selected,
                                            ) ===
                                            (i === 3),
                                        )
                                        .map((l) => l.name)
                                        .join(", ") || "—"}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            <div className="space-y-2">
              {(Array.isArray(detail.lineItems)
                ? (detail.lineItems as OperationResource[])
                : []
              ).map((line) => (
                <Card key={line.id}>
                  <CardContent className="flex items-start justify-between gap-4 p-3">
                    <div>
                      <p className="font-medium text-ink">
                        {String(line.name)}
                      </p>
                      <p className="text-xs text-muted">
                        {String(line.description ?? "")}
                      </p>
                    </div>
                    <p className="shrink-0 font-semibold text-ink">
                      {amount(line.lineTotalMinor, detail.currency)}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
            <Card>
              <CardContent className="p-4">
                <p className="font-semibold text-ink">Negociere</p>
                <div className="mt-3 space-y-2" aria-live="polite">
                  {negotiationLoading ? (
                    <p className="text-sm text-muted">Se încarcă discuția…</p>
                  ) : negotiationMessages.length ? (
                    negotiationMessages.map((item) => (
                      <div key={item.id} className="rounded-lg bg-subtle p-3">
                        <div className="flex items-center justify-between gap-3 text-xs text-muted">
                          <span>
                            {String(item.senderType) === "VENDOR"
                              ? "Furnizor"
                              : "Echipa nunții"}
                          </span>
                          <span>
                            {item.createdAt
                              ? new Date(String(item.createdAt)).toLocaleString(
                                  "ro-RO",
                                )
                              : ""}
                          </span>
                        </div>
                        <p className="mt-1 whitespace-pre-wrap text-sm text-ink">
                          {String(item.body ?? "")}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-sm text-muted">
                      Nu există încă mesaje. Poți începe conversația mai jos.
                    </p>
                  )}
                </div>
                <Field label="Mesaj nou" className="mt-3">
                  <Textarea
                    value={message}
                    onChange={(event) => setMessage(event.target.value)}
                    placeholder="Cere o clarificare sau o revizie…"
                  />
                </Field>
                {["SUBMITTED", "UNDER_REVIEW", "REVISED"].includes(
                  String(detail.status),
                ) ? (
                  <Button
                    variant="outline"
                    size="sm"
                    className="mr-2 mt-2"
                    disabled={
                      !message.trim() ||
                      !canReview ||
                      !permissions.includes("offer.request_revision")
                    }
                    onClick={() =>
                      void transition(
                        detail,
                        "REQUEST_REVISION",
                        message.trim(),
                      )
                    }
                  >
                    Cere revizuire
                  </Button>
                ) : null}
                <Button
                  className="mt-2"
                  size="sm"
                  disabled={
                    !message.trim() ||
                    negotiationLoading ||
                    !permissions.includes("offer.request_revision")
                  }
                  onClick={() => void sendMessage()}
                >
                  <MessageSquare className="size-4" />
                  Trimite
                </Button>
              </CardContent>
            </Card>
            <p className="rounded-lg bg-subtle p-3 text-xs text-muted">
              Totalurile, discountul și taxele sunt calculate pe server.
              Acceptarea creează rezervarea, contractul și poziția bugetară.
              PDF-ul contractului este disponibil în Contracte.
            </p>
          </div>
        ) : null}
      </Drawer>
      <ConfirmDialog
        open={Boolean(confirm)}
        onClose={() => setConfirm(null)}
        onConfirm={() => {
          if (detail && confirm) void transition(detail, confirm);
          setConfirm(null);
        }}
        title={confirm === "ACCEPT" ? "Accepți oferta?" : "Refuzi oferta?"}
        description={
          confirm === "ACCEPT"
            ? "Se creează rezervarea, contractul și poziția bugetară. Celelalte oferte pentru această cerere vor fi refuzate."
            : "Furnizorul va vedea starea actualizată. Datele istorice rămân păstrate."
        }
        confirmLabel={confirm === "ACCEPT" ? "Acceptă oferta" : "Refuză"}
        destructive={confirm === "REJECT"}
      />
    </div>
  );
}

function label(value: string) {
  return (
    (
      {
        ALL: "Toate",
        SUBMITTED: "Primite",
        UNDER_REVIEW: "În analiză",
        REVISION_REQUESTED: "Revizie cerută",
        REVISED: "Revizuite",
        ACCEPTED: "Acceptate",
        REJECTED: "Refuzate",
        WITHDRAWN: "Retrase",
      } as Record<string, string>
    )[value] ?? value.toLowerCase().replaceAll("_", " ")
  );
}
function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}
