"use client";
import * as React from "react";
import Link from "next/link";
import {
  Archive,
  CalendarDays,
  Download,
  FileText,
  Image as ImageIcon,
  Search,
  ShieldCheck,
  Users,
  ArrowRight,
} from "lucide-react";
import { useWorkspace } from "@/lib/api/workspace-context";
import {
  apiErrorMessage,
  weddingOsApi,
  type OperationResource,
} from "@/lib/api/client";
import {
  Button,
  Card,
  CardContent,
  EmptyState,
  ErrorState,
  Input,
  PageHeader,
  useToast,
} from "@/components/ui";

export default function ArchivePage() {
  const { currentWorkspace, bootstrap, demoMode } = useWorkspace();
  if (!currentWorkspace && !demoMode) return null;
  return (
    <ConnectedArchive
      key={demoMode ? "demo" : currentWorkspace?.id}
      workspaceId={currentWorkspace?.id ?? ""}
      title={currentWorkspace?.title ?? "Exemplu"}
      eventDate={currentWorkspace?.eventDate ?? null}
      capabilities={bootstrap?.membership.capabilities ?? []}
      demo={demoMode}
    />
  );
}
function ConnectedArchive({
  workspaceId,
  title,
  eventDate,
  capabilities,
  demo,
}: {
  workspaceId: string;
  title: string;
  eventDate: string | null;
  capabilities: string[];
  demo: boolean;
}) {
  const [documents, setDocuments] = React.useState<OperationResource[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const { toast } = useToast();
  const [query, setQuery] = React.useState("");
  const [plans, setPlans] = React.useState<OperationResource[]>([]);
  const canReadDocuments = demo || capabilities.includes("document.read");
  const readHistory = demo || capabilities.includes("wedding_day.read");
  const load = React.useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      if (demo) {
        setDocuments([
          {
            id: "demo",
            version: 1,
            title: "Planul meselor · Familia Pop",
            status: "AVAILABLE",
          },
        ]);
        setPlans([
          {
            id: "demo-plan",
            version: 1,
            name: "Recepția · exemplu demo",
            status: "COMPLETED",
          },
        ]);
        return;
      }
      const [docs, history] = await Promise.all([
        canReadDocuments ? weddingOsApi.documents(workspaceId) : { items: [] },
        readHistory ? weddingOsApi.eventDayPlans(workspaceId) : { items: [] },
      ]);
      setDocuments(docs.items);
      setPlans(
        history.items.filter(
          (p) => p.status === "COMPLETED" || p.status === "ARCHIVED",
        ),
      );
    } catch (e) {
      setError(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [workspaceId, demo, canReadDocuments, readHistory]);
  React.useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  if (loading)
    return <div className="h-72 animate-pulse rounded-xl bg-subtle" />;
  if (error)
    return (
      <ErrorState
        title="Arhiva nu poate fi încărcată"
        description={error}
        onRetry={() => void load()}
      />
    );

  const available = documents.filter((item) => item.status === "AVAILABLE");
  const processing = documents.filter((item) => item.status === "PROCESSING");
  const quarantined = documents.filter((item) => item.status === "QUARANTINED");
  const can = (capability: string) => demo || capabilities.includes(capability);
  const normalize = (text: string) =>
    text.normalize("NFD").replace(/\p{M}/gu, "").trim().toLowerCase();
  const matches = (value: unknown) =>
    normalize(String(value ?? "")).includes(normalize(query));
  const history = plans.filter((p) => matches(p.name));
  const results = documents.filter((d) => matches(d.title));

  const sections = [
    {
      title: "Documente și fișiere",
      description:
        "Documente private, scanate antivirus și disponibile prin download securizat.",
      count: `${available.length} disponibile`,
      href: "/documents",
      icon: FileText,
      visible: can("document.read"),
    },
    {
      title: "Contracte",
      description:
        "Versiuni, semnături și dovezi păstrate în registrul comercial.",
      count: "Deschide registrul",
      href: "/contracts",
      icon: ShieldCheck,
      visible: can("contract.read"),
    },
    {
      title: "Galeria invitaților",
      description:
        "Fotografii aprobate, respinse și în curs de moderare din ziua evenimentului.",
      count: "Deschide galeria",
      href: "/moments",
      icon: ImageIcon,
      visible: can("gallery.read"),
    },
    {
      title: "Invitați și RSVP",
      description:
        "Lista curentă, răspunsurile, meniurile și nevoile logistice persistente.",
      count: "Deschide evidența",
      href: "/guests",
      icon: Users,
      visible: can("guest.read"),
    },
  ].filter(
    (section) =>
      section.visible && matches(section.title + " " + section.description),
  );

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <PageHeader
        title="Arhivă"
        description={`${demo ? "Exemplu demo" : "Index pentru " + title} · Caută documente, planuri închise și secțiuni. Arhiva nu restaurează elemente șterse.`}
        meta={
          eventDate ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-muted">
              <CalendarDays className="size-3.5" aria-hidden />
              Eveniment:{" "}
              {new Intl.DateTimeFormat("ro-RO", {
                dateStyle: "long",
                timeZone: "UTC",
              }).format(new Date(`${eventDate}T00:00:00.000Z`))}
            </span>
          ) : null
        }
        actions={
          canReadDocuments && !demo ? (
            <Link
              href="/documents"
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-brand px-4 text-sm font-semibold text-on-brand hover:bg-brand-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <Download className="size-4" aria-hidden />
              Deschide downloadurile securizate
            </Link>
          ) : null
        }
      />

      {canReadDocuments && (
        <div className="grid gap-3 sm:grid-cols-3">
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted">Fișiere disponibile</p>
              <p className="mt-1 text-2xl font-semibold text-ink">
                {available.length}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted">În procesare</p>
              <p className="mt-1 text-2xl font-semibold text-ink">
                {processing.length}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <p className="text-xs text-muted">Blocate de securitate</p>
              <p className="mt-1 text-2xl font-semibold text-ink">
                {quarantined.length}
              </p>
            </CardContent>
          </Card>
        </div>
      )}
      <Input
        icon={<Search className="size-4" />}
        aria-label="Caută în arhivă"
        placeholder="Document, plan sau secțiune…"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {history.length > 0 && (
        <section>
          <h2 className="mb-2 font-semibold">Planuri închise</h2>
          {history.map((plan) => (
            <div
              key={plan.id}
              className="flex flex-wrap justify-between gap-2 rounded-lg border border-line p-3 text-sm"
            >
              <strong>{plan.name}</strong>
              <span>
                Finalizat{" "}
                {plan.endedAt
                  ? new Date(String(plan.endedAt)).toLocaleString("ro-RO")
                  : ""}
              </span>
            </div>
          ))}
        </section>
      )}
      {results.length > 0 && (
        <section>
          <h2 className="mb-2 font-semibold">
            Documente găsite · {results.length}
          </h2>
          {results.map((d) => (
            <div
              key={d.id}
              className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-2 text-sm"
            >
              <span>{String(d.title)}</span>
              {d.status === "AVAILABLE" && !demo && can("document.download") ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={async () => {
                    try {
                      const file = await weddingOsApi.createDocumentDownload(
                        workspaceId,
                        d.id,
                      );
                      window.location.assign(file.url);
                    } catch (e) {
                      toast({
                        title: "Descărcare indisponibilă",
                        description: apiErrorMessage(e),
                        variant: "error",
                      });
                    }
                  }}
                >
                  Descarcă
                </Button>
              ) : (
                <span>
                  {d.status === "AVAILABLE"
                    ? "Disponibil"
                    : d.status === "PROCESSING"
                      ? "În procesare"
                      : "Indisponibil"}
                </span>
              )}
            </div>
          ))}
        </section>
      )}
      {sections.length ? (
        <div className="grid gap-4 md:grid-cols-2">
          {sections.map((section) => (
            <Card key={section.href}>
              <CardContent className="flex h-full flex-col p-5">
                <span className="flex size-11 items-center justify-center rounded-xl bg-brand-soft text-brand">
                  <section.icon className="size-5" aria-hidden />
                </span>
                <h2 className="mt-4 text-lg font-semibold text-ink">
                  {section.title}
                </h2>
                <p className="mt-1 flex-1 text-sm leading-relaxed text-muted">
                  {section.description}
                </p>
                <Link
                  href={section.href + (demo ? "?demo=1" : "")}
                  className="mt-4 inline-flex min-h-11 items-center gap-2 font-semibold text-brand hover:underline"
                >
                  {section.count}
                  <ArrowRight className="size-4" aria-hidden />
                </Link>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : history.length || results.length ? null : (
        <EmptyState
          icon={Archive}
          title={
            query ? "Niciun rezultat în arhivă" : "Acces limitat la arhivă"
          }
          description={
            query
              ? "Încearcă alt nume sau șterge filtrul."
              : "Rolul curent nu include alte categorii de evidențe."
          }
        />
      )}
    </div>
  );
}
