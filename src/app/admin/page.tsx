"use client";
import Link from "next/link";

import * as React from "react";
import { useConfirmation } from "@/components/admin/actions";
import Image from "next/image";
import {
  Activity,
  AlertTriangle,
  Building2,
  Database,
  Gauge,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";
import { PortalShell } from "@/components/portals/portal-shell";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardSkeleton,
  CardTitle,
  Input,
  Modal,
  Table,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  TBody,
  TD,
  TH,
  THead,
  TR,
  StatCard,
  useToast,
} from "@/components/ui";
import {
  apiErrorMessage,
  type PlatformDashboardResource,
  type PlatformSystemStatusResource,
  type PlatformUserResource,
  weddingOsApi,
} from "@/lib/api/client";

type AdminState = {
  mfa: {
    required: boolean;
    enrolled: boolean;
    pendingEnrollmentId: string | null;
    recoveryCodesRemaining: number;
  };
  dashboard: PlatformDashboardResource;
  system: PlatformSystemStatusResource;
  users: PlatformUserResource[];
  unavailable: string[];
  permissions: string[];
};

const environmentLabel: Record<string, string> = {
  development: "Dezvoltare",
  staging: "Preproducție",
  production: "Producție",
};

const systemStatusLabel: Record<string, string> = {
  OPERATIONAL: "Operațional",
  DEGRADED: "Degradat",
  OUTAGE: "Indisponibil",
};

const readinessLabel: Record<string, string> = {
  gitProvenance: "Proveniență Git",
  stagingConfigured: "Mediu de preproducție",
  tlsConfigured: "TLS configurat",
  offHostBackupConfigured: "Backup în afara infrastructurii",
};

const readinessVerdictLabel: Record<string, string> = {
  CONTROLLED_BETA_ONLY: "Doar pentru beta controlată",
};

export default function AdminPage() {
  const [codes, setCodes] = React.useState<string[]>([]);
  const { ask, authorize, dialog } = useConfirmation();
  const { toast } = useToast();
  const [state, setState] = React.useState<AdminState | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [query, setQuery] = React.useState("");
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [enrollment, setEnrollment] = React.useState<{
    enrollmentId: string;
    qrDataUrl: string;
    secret: string;
  } | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const unavailable: string[] = [];
      const [mfa, dashboard, system, users, access] = await Promise.all([
        weddingOsApi.mfaStatus(),
        weddingOsApi.platformDashboard(),
        weddingOsApi.platformSystemStatus().catch(() => {
          unavailable.push("servicii");
          return {
            status: "indisponibil",
            services: {},
            providers: {},
            maintenance: null,
            latestBackup: null,
            latestRestore: null,
            environment: "",
          };
        }),
        weddingOsApi.platformUsers().catch(() => {
          unavailable.push("utilizatori");
          return { items: [] };
        }),
        weddingOsApi
          .platformHistory("users")
          .catch(() => ({ permissions: [] })),
      ]);
      setState({
        mfa,
        dashboard,
        system,
        users: users.items,
        permissions: access.permissions,
        unavailable,
      });
    } catch (caught) {
      setError(apiErrorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const changeUser = async (user: PlatformUserResource) => {
    const action = user.status === "SUSPENDED" ? "reactivate" : "suspend";
    const verb = action === "suspend" ? "suspendarea" : "reactivarea";
    const reason = await ask(
      `Confirmi ${verb} contului ${user.email}? Sesiunile active sunt revocate la suspendare.`,
    );
    if (!reason) return;
    setBusyId(user.id);
    try {
      if (action === "suspend" && !(await authorize("USER_SUSPEND"))) return;
      const updated = await weddingOsApi.changePlatformUserStatus(
        user.id,
        action,
        user.version,
        reason.trim(),
      );
      setState((current) =>
        current
          ? {
              ...current,
              users: current.users.map((item) =>
                item.id === updated.id ? updated : item,
              ),
            }
          : current,
      );
      toast({
        title: action === "suspend" ? "Cont suspendat" : "Cont reactivat",
        description: "Acțiunea a fost înregistrată în auditul platformei.",
        variant: "success",
      });
    } catch (caught) {
      toast({
        title: "Acțiunea nu a fost aplicată",
        description: apiErrorMessage(caught),
        variant: "error",
      });
      await load();
    } finally {
      setBusyId(null);
    }
  };

  const startMfaEnrollment = async () => {
    try {
      const result = await weddingOsApi.enrollMfa();
      setEnrollment({
        enrollmentId: result.enrollmentId,
        qrDataUrl: result.qrDataUrl,
        secret: result.secret,
      });
    } catch (caught) {
      toast({
        title: "Configurarea MFA nu este disponibilă",
        description: apiErrorMessage(caught),
        variant: "error",
      });
    }
  };

  const confirmMfaEnrollment = async () => {
    if (!enrollment) return;
    const code = await ask("Cod din aplicația de autentificare", true);
    if (!code) return;
    try {
      const result = await weddingOsApi.confirmMfa(
        enrollment.enrollmentId,
        code.trim(),
      );
      setCodes(result.recoveryCodes);
      setEnrollment(null);
      await load();
    } catch (caught) {
      toast({
        title: "Cod MFA invalid",
        description: apiErrorMessage(caught),
        variant: "error",
      });
    }
  };

  if (loading && !state) {
    return (
      <PortalShell
        role="Platform Admin"
        title="Centru de control"
        subtitle="Starea reală a platformei, accesibilă numai prin capabilități administrative."
        backHref="/start"
        backLabel="Cont și contexte"
      >
        <CardSkeleton lines={8} />
      </PortalShell>
    );
  }

  if (error || !state) {
    return (
      <PortalShell
        role="Platform Admin"
        title="Acces administrativ"
        subtitle="Această zonă necesită un grant activ pentru mediul curent."
        backHref="/start"
        backLabel="Cont și contexte"
      >
        <Card>
          <CardContent className="p-6">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 size-5 text-danger" />
              <div>
                <p className="font-semibold text-ink">
                  Acces refuzat sau serviciu indisponibil
                </p>
                <p className="mt-1 text-sm text-muted">
                  {error ?? "Datele administrative nu sunt disponibile."}
                </p>
                <Button
                  className="mt-4"
                  variant="outline"
                  onClick={() => void load()}
                >
                  <RefreshCw className="size-4" />
                  Reîncearcă
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      </PortalShell>
    );
  }

  const users = state.users.filter((user) =>
    `${user.email} ${user.profile?.firstName ?? ""} ${user.profile?.lastName ?? ""}`
      .toLocaleLowerCase("ro-RO")
      .includes(query.toLocaleLowerCase("ro-RO")),
  );
  const readiness = state.dashboard.productionReadiness;

  return (
    <PortalShell
      role="Platform Admin"
      title="Centru de control"
      subtitle="Administrare, confidențialitate, securitate și operare pe date persistente."
      backHref="/start"
      backLabel="Cont și contexte"
    >
      {dialog}
      <Modal
        open={codes.length > 0}
        onClose={() => setCodes([])}
        title="Coduri de recuperare"
      >
        <p>
          Păstrează codurile într-un loc sigur. Sunt afișate o singură dată.
        </p>
        <pre className="my-4 select-all">{codes.join("\n")}</pre>
        <Button onClick={() => setCodes([])}>Am salvat codurile</Button>
      </Modal>
      {state.unavailable.length > 0 && (
        <p role="status">
          Date indisponibile pentru {state.unavailable.join(", ")}
        </p>
      )}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="info">
            {environmentLabel[state.dashboard.environment] ??
              state.dashboard.environment}
          </Badge>
          <Badge
            variant={
              state.system.status === "OPERATIONAL" ? "success" : "warning"
            }
            dot
          >
            {systemStatusLabel[state.system.status] ?? state.system.status}
          </Badge>
          <Badge variant="warning">
            {readinessVerdictLabel[readiness.verdict] ??
              readiness.verdict.replaceAll("_", " ")}
          </Badge>
        </div>
        <Button
          variant="outline"
          size="sm"
          loading={loading}
          onClick={() => void load()}
        >
          <RefreshCw className="size-4" />
          Actualizează
        </Button>
      </div>

      <section
        aria-label="Rezumat platformă"
        className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
      >
        <StatCard
          label="Utilizatori"
          value={state.dashboard.counts.users}
          hint="Conturi înregistrate"
          icon={Users}
        />
        <StatCard
          label="Spații de lucru"
          value={state.dashboard.counts.workspaces}
          hint="Spații create în platformă"
          icon={Activity}
        />
        <StatCard
          label="Organizații de furnizori"
          value={state.dashboard.counts.vendors}
          hint="Conturi comerciale"
          icon={Building2}
        />
        <StatCard
          label="Alerte deschise"
          value={state.dashboard.counts.alertsOpen}
          hint="Semnale care necesită verificare"
          icon={AlertTriangle}
          tone={state.dashboard.counts.alertsOpen ? "danger" : "default"}
        />
      </section>

      {state.mfa.required && !state.mfa.enrolled ? (
        <Card className="mt-6 border-warning/30">
          <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4.5">
            <div>
              <p className="font-semibold text-ink">
                MFA este obligatoriu pentru rolul tău
              </p>
              <p className="mt-1 text-sm text-muted">
                Operațiile critice rămân blocate până confirmi TOTP și salvezi
                codurile de recuperare.
              </p>
            </div>
            <Button onClick={() => void startMfaEnrollment()}>
              Configurează MFA
            </Button>
            {enrollment ? (
              <div className="w-full rounded-lg bg-subtle p-4">
                <div className="flex flex-wrap items-center gap-4">
                  <Image
                    unoptimized
                    width={160}
                    height={160}
                    src={enrollment.qrDataUrl}
                    alt="Cod QR pentru configurarea TOTP"
                    className="size-40 rounded-lg bg-white p-2"
                  />
                  <div>
                    <p className="text-xs text-muted">
                      Cheie manuală (afișată numai în timpul configurării)
                    </p>
                    <code className="mt-1 block break-all text-xs text-ink">
                      {enrollment.secret}
                    </code>
                    <Button
                      className="mt-3"
                      size="sm"
                      onClick={() => void confirmMfaEnrollment()}
                    >
                      Confirmă codul TOTP
                    </Button>
                  </div>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : state.mfa.enrolled ? (
        <div className="mt-6 flex items-center gap-2 rounded-lg border border-success/20 bg-success-soft px-4 py-3 text-sm text-ink">
          <ShieldCheck className="size-4 text-success" />
          MFA activ · {state.mfa.recoveryCodesRemaining} coduri de recuperare
          disponibile
        </div>
      ) : null}

      <Tabs defaultValue="overview" className="mt-6">
        <TabsList>
          <TabsTrigger value="overview">Operațiuni</TabsTrigger>
          <TabsTrigger value="users">Utilizatori</TabsTrigger>
          <TabsTrigger value="privacy">Confidențialitate</TabsTrigger>
          <TabsTrigger value="delivery">Backup și versiuni</TabsTrigger>
        </TabsList>

        <TabsContent
          value="overview"
          className="mt-5 grid gap-5 lg:grid-cols-2"
        >
          <Card>
            <CardHeader>
              <CardTitle>Starea serviciilor</CardTitle>
              <Gauge className="size-4 text-success" />
            </CardHeader>
            <CardContent>
              {Object.entries(state.system.services).map(([name, service]) => (
                <div
                  key={name}
                  className="flex items-center justify-between gap-3 border-t border-line py-3 first:border-t-0 first:pt-0 last:pb-0"
                >
                  <span className="text-sm font-medium capitalize text-ink">
                    {name}
                  </span>
                  <Badge
                    variant={service.status === "UP" ? "success" : "warning"}
                    dot
                  >
                    {service.status}
                  </Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Furnizori configurați</CardTitle>
              <Database className="size-4 text-faint" />
            </CardHeader>
            <CardContent>
              {Object.entries(state.system.providers).map(([name, value]) => (
                <div
                  key={name}
                  className="flex items-center justify-between gap-3 border-t border-line py-3 first:border-t-0 first:pt-0 last:pb-0"
                >
                  <span className="text-sm capitalize text-muted">{name}</span>
                  <Badge variant={value === "fake" ? "warning" : "neutral"}>
                    {value}
                  </Badge>
                </div>
              ))}
            </CardContent>
          </Card>
          <Card className="lg:col-span-2">
            <CardHeader>
              <div>
                <CardTitle>Pregătire pentru lansare</CardTitle>
                <CardDescription>
                  Condițiile tehnice verificate pentru mediul curent.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="grid gap-x-6 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(readiness)
                .filter(([key]) => key !== "verdict")
                .map(([key, value]) => (
                  <div
                    key={key}
                    className="flex items-center justify-between gap-3 border-t border-line py-3"
                  >
                    <p className="text-[13px] text-muted">
                      {readinessLabel[key] ?? key.replaceAll(/([A-Z])/g, " $1")}
                    </p>
                    <Badge variant={value ? "success" : "warning"}>
                      {value ? "Confirmat" : "Lipsește"}
                    </Badge>
                  </div>
                ))}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="users" className="mt-5">
          <div className="mb-4 max-w-sm">
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              icon={<Search className="size-4" />}
              placeholder="Caută utilizator…"
            />
          </div>
          <Table minWidth="760px">
            <THead>
              <TR>
                <TH>Utilizator</TH>
                <TH>Stare</TH>
                <TH>Spații de lucru</TH>
                <TH>Sesiuni</TH>
                <TH align="right">Acțiune</TH>
              </TR>
            </THead>
            <TBody>
              {users.map((user) => (
                <TR key={user.id}>
                  <TD>
                    <p className="font-medium">
                      {[user.profile?.firstName, user.profile?.lastName]
                        .filter(Boolean)
                        .join(" ") || "Fără nume"}
                    </p>
                    <p className="text-xs text-muted">{user.email}</p>
                  </TD>
                  <TD>
                    <Badge
                      variant={user.status === "ACTIVE" ? "success" : "danger"}
                    >
                      {user.status === "ACTIVE"
                        ? "Activ"
                        : user.status === "SUSPENDED"
                          ? "Suspendat"
                          : user.status}
                    </Badge>
                  </TD>
                  <TD>{user.membershipCount}</TD>
                  <TD>{user.sessionCount}</TD>
                  <TD align="right">
                    <Button
                      size="sm"
                      variant={
                        user.status === "ACTIVE"
                          ? "destructive-outline"
                          : "outline"
                      }
                      disabled={
                        !state.permissions.includes(
                          user.status === "SUSPENDED"
                            ? "platform.user.reactivate"
                            : "platform.user.suspend",
                        )
                      }
                      loading={busyId === user.id}
                      onClick={() => void changeUser(user)}
                    >
                      {user.status === "ACTIVE" ? "Suspendă" : "Reactivează"}
                    </Button>
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </TabsContent>

        <TabsContent value="privacy" className="mt-5 grid gap-4 sm:grid-cols-3">
          <StatCard
            label="Cereri active"
            value={state.dashboard.counts.supportOpen}
            hint="Asistența și confidențialitatea au fluxuri auditate separat."
          />
          <StatCard
            label="Incidente"
            value={state.dashboard.counts.incidentsOpen}
            hint="Evenimente persistente, fără conținut brut în această vedere."
            tone={state.dashboard.counts.incidentsOpen ? "warning" : "default"}
          />
          <StatCard
            label="Alerte de securitate"
            value={state.dashboard.counts.alertsOpen}
            hint="Deduplicate și vizibile numai rolurilor autorizate."
            tone={state.dashboard.counts.alertsOpen ? "danger" : "default"}
          />
        </TabsContent>

        <TabsContent
          value="delivery"
          className="mt-5 grid gap-4 sm:grid-cols-3"
        >
          <Link href="/admin/backups">
            Copii de siguranță ·{" "}
            {String(state.system.latestBackup?.status ?? "Vezi istoricul")}
          </Link>
          <Link href="/admin/restores">
            Restaurări ·{" "}
            {String(state.system.latestRestore?.status ?? "Vezi istoricul")}
          </Link>
          <Link href="/admin/releases">
            Versiuni candidate ·{" "}
            {readinessVerdictLabel[readiness.verdict] ?? readiness.verdict}
          </Link>
        </TabsContent>
      </Tabs>
    </PortalShell>
  );
}
