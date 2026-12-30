"use client";

import * as React from "react";
import Link from "next/link";
import { ReplySheet } from "@/components/invitations/reply-sheet";
import { snapshotFromPersisted, type InvitationEditorSnapshot } from "@/lib/invitations/editor-model";
import type { ReplyPayload } from "@/lib/invitations/reply-model";
import {
  Armchair,
  BedDouble,
  Bus,
  ImageIcon,
  QrCode,
  Radio,
  Upload,
  Users,
} from "lucide-react";
import type { GuestRsvpBootstrapResource } from "@weddingos/contracts";
import { apiErrorMessage, weddingOsApi } from "@/lib/api/client";
import { PortalShell } from "@/components/portals/portal-shell";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  useToast,
} from "@/components/ui";

export type EventItem = {
  id: string;
  title?: string;
  startAt?: string | null;
  timezone?: string;
  locationName?: string | null;
  locationAddress?: string | null;
  rsvpEnabled?: boolean;
  directions?: {
    googleMaps?: string;
    waze?: string;
    appleMaps?: string;
  } | null;
};
export type GuestOperations = {
  seating?: Array<Record<string, unknown>>;
  transport?: Array<Record<string, unknown>>;
  accommodation?: Array<Record<string, unknown>>;
};
export default function GuestRsvpPage() {
  const [token, setToken] = React.useState("");
  const [data, setData] = React.useState<GuestRsvpBootstrapResource>();
  const [snapshot, setSnapshot] = React.useState<InvitationEditorSnapshot>();
  const [error, setError] = React.useState("");
  const [refreshFailed, setRefreshFailed] = React.useState(false);

  React.useEffect(() => {
    let active = true;
    const timer = window.setTimeout(async () => {
      const value = new URLSearchParams(window.location.search).get("token");
      if (!value) {
        setError("Linkul personal lipsește. Folosește linkul sau codul QR primit de la organizatori.");
        return;
      }
      try {
        // The narrow RSVP endpoint owns all permissions. Read the published
        // recipient variant for presentation only, without marking it opened.
        const [resource, invitation] = await Promise.all([
          weddingOsApi.guestRsvpBootstrap(value),
          weddingOsApi.guestInvitation(value).then(({ invitation }) =>
            snapshotFromPersisted(invitation.document.sections, invitation.settings)
          ).catch(() => undefined),
        ]);
        if (!active) return;
        setToken(value);
        setSnapshot(invitation);
        setData(resource);
      } catch (caught) {
        if (active) setError(apiErrorMessage(caught));
      }
    }, 0);
    return () => {active = false; window.clearTimeout(timer);};
  }, []);

  if (!data) return (
    <PortalShell role="Confirmare RSVP" title="Confirmare RSVP" subtitle="Acces prin linkul personal." backHref="/guest" backLabel="invitație">
      {error ? <EmptyState icon={Users} title="Accesul invitației nu este disponibil" description={error}/> :
        <Card><CardContent className="p-8 text-sm text-muted">Se verifică linkul personal…</CardContent></Card>}
    </PortalShell>
  );
  const save = async (payload: ReplyPayload) => {
    if (!token || !data.allowEdits || refreshFailed || data.rsvpConfig.attendanceEnabled === false) return;
    try {
      await weddingOsApi.submitGuestRsvp({
        ...payload, token, version: Number(data.rsvp.version ?? 1), idempotencyKey: crypto.randomUUID(),
      });
    } catch (caught) {
      throw new Error(apiErrorMessage(caught));
    }
    try { setData(await weddingOsApi.guestRsvpBootstrap(token)); }
    catch { setRefreshFailed(true); }
  };
  return (
    <main>
      <ReplySheet data={data} snapshot={snapshot} onSave={save} locked={refreshFailed} back={`/guest?token=${encodeURIComponent(token)}`}/>
      <nav aria-label="Navigare invitat" className="flex justify-center py-3">
        <Link href={`/guest/companion?token=${encodeURIComponent(token)}`} className="inline-flex min-h-11 items-center text-sm font-semibold text-brand underline">
          Detaliile evenimentului
        </Link>
      </nav>
    </main>
  );
}

export function GuestEventDayPanel({
  token,
  events,
}: {
  token: string;
  events: EventItem[];
}) {
  const { toast } = useToast();
  const [live, setLive] = React.useState<Record<string, unknown> | null>(null);
  const [credential, setCredential] = React.useState<Record<
    string,
    unknown
  > | null>(null);
  const [moments, setMoments] = React.useState<Array<Record<string, unknown>>>(
    [],
  );
  const [gallery, setGallery] = React.useState<Array<Record<string, unknown>>>(
    [],
  );
  const [loading, setLoading] = React.useState(true);
  const [uploading, setUploading] = React.useState(false);

  const load = React.useCallback(async () => {
    try {
      const [nextLive, nextCredential, nextMoments, nextGallery] =
        await Promise.allSettled([
          weddingOsApi.guestEventDayLive(token),
          weddingOsApi.guestCheckInCredential(token),
          weddingOsApi.guestMoments(token),
          weddingOsApi.guestGallery(token),
        ]);
      setLive(nextLive.status === "fulfilled" ? nextLive.value : null);
      setCredential(
        nextCredential.status === "fulfilled" ? nextCredential.value : null,
      );
      setMoments(
        nextMoments.status === "fulfilled" ? nextMoments.value.items : [],
      );
      setGallery(
        nextGallery.status === "fulfilled" ? nextGallery.value.items : [],
      );
      if (nextGallery.status === "rejected") throw nextGallery.reason;
    } catch (caught) {
      toast({
        title: "Datele live nu sunt disponibile",
        description: apiErrorMessage(caught),
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [toast, token]);

  React.useEffect(() => {
    const initialLoad = window.setTimeout(() => void load(), 0);
    const timer = window.setInterval(() => void load(), 20_000);
    const stream = new EventSource(
      `/api/v1/guest/event-day/live/stream?token=${encodeURIComponent(token)}`,
    );
    const refresh = () => void load();
    for (const eventName of [
      "wedding_day.plan_live.v1",
      "wedding_day.plan_paused.v1",
      "wedding_day.announcement_published.v1",
    ])
      stream.addEventListener(eventName, refresh);
    return () => {
      window.clearTimeout(initialLoad);
      window.clearInterval(timer);
      stream.close();
    };
  }, [load, token]);

  const uploadMoment = async (file: File) => {
    const event = events[0];
    if (!event) {
      toast({ title: "Eveniment indisponibil", variant: "warning" });
      return;
    }
    setUploading(true);
    try {
      const checksumSha256 = await sha256(file);
      const mediaType = file.type.startsWith("video/") ? "VIDEO" : "IMAGE";
      const created = await weddingOsApi.createGuestMoment(token, {
        weddingEventId: event.id,
        mediaType,
        originalFileName: file.name,
        contentType: file.type,
        sizeBytes: file.size,
        checksumSha256,
      });
      await weddingOsApi.putSignedUpload(
        created.upload.url,
        file,
        created.upload.headers,
      );
      await weddingOsApi.completeGuestMoment(
        token,
        created.moment.id,
        checksumSha256,
      );
      await load();
      toast({
        title: "Moment încărcat",
        description:
          "Fișierul este verificat anti-malware și intră în moderare înainte de publicare.",
        variant: "success",
      });
    } catch (caught) {
      toast({
        title: "Încărcarea nu a reușit",
        description: apiErrorMessage(caught),
        variant: "error",
      });
    } finally {
      setUploading(false);
    }
  };

  if (loading)
    return (
      <Card className="mt-8">
        <CardContent className="p-6 text-sm text-muted">
          Se încarcă experiența live…
        </CardContent>
      </Card>
    );

  const announcements = Array.isArray(live?.announcements)
    ? (live.announcements as Array<Record<string, unknown>>)
    : [];
  const checkIns = Array.isArray(live?.checkIns)
    ? (live.checkIns as Array<Record<string, unknown>>)
    : [];

  return (
    <section
      className="mt-10 grid gap-5 lg:grid-cols-3"
      data-testid="guest-wedding-day-live"
    >
      <header className="lg:col-span-3">
        <h2 className="font-brand text-2xl font-semibold leading-tight tracking-[-0.02em] text-ink">
          În ziua evenimentului
        </h2>
        <p className="mt-1 max-w-2xl text-sm leading-6 text-muted">
          Aici găsești accesul la check-in, anunțurile organizatorilor și
          momentele împărtășite de invitați.
        </p>
      </header>
      <Card>
        <CardHeader>
          <CardTitle>Check-in rapid</CardTitle>
          <QrCode className="size-4 text-brand" />
        </CardHeader>
        <CardContent>
          {credential ? (
            <>
              {/* The SVG endpoint resolves the opaque, household-scoped credential server-side. */}
              {/* eslint-disable-next-line @next/next/no-img-element -- QR access requires the current guest token and bypasses the image optimizer */}
              <img
                src={`/api/v1/guest/check-in/credential/qr?token=${encodeURIComponent(token)}`}
                alt="Cod QR personal pentru check-in"
                className="mx-auto aspect-square w-full max-w-52 rounded-xl border border-line bg-white p-2"
              />
              <div className="mt-3 flex items-center justify-between gap-2">
                <Badge variant="success" dot>
                  {String(credential.status)}
                </Badge>
                <span className="text-xs text-faint">
                  {
                    checkIns.filter((item) => item.status === "CHECKED_IN")
                      .length
                  }{" "}
                  persoane înregistrate
                </span>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-muted">
                Prezintă acest cod la stația de check-in. Codul nu conține nume,
                e-mail sau alte date personale.
              </p>
            </>
          ) : (
            <p className="text-sm text-muted">
              Check-in-ul nu este activ pentru acest eveniment.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Anunțuri în timp real</CardTitle>
          <Radio className="size-4 text-brand" />
        </CardHeader>
        <CardContent className="space-y-3">
          {announcements.length ? (
            announcements.slice(0, 5).map((announcement) => (
              <div
                key={String(announcement.id)}
                className="rounded-lg bg-subtle p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-ink">
                    {String(announcement.title)}
                  </p>
                  <Badge
                    variant={
                      announcement.priority === "URGENT" ? "danger" : "neutral"
                    }
                  >
                    {String(announcement.priority)}
                  </Badge>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-muted">
                  {String(announcement.body)}
                </p>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted">Nu există anunțuri active.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Momentele invitaților</CardTitle>
          <ImageIcon className="size-4 text-brand" />
        </CardHeader>
        <CardContent>
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-line-strong px-4 py-6 text-sm font-medium text-ink transition-colors hover:border-brand hover:bg-brand-soft/40">
            <Upload className="size-4" />
            {uploading
              ? "Se încarcă și se verifică…"
              : "Adaugă o fotografie sau un videoclip"}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime"
              className="sr-only"
              disabled={uploading}
              onChange={(change) => {
                const file = change.target.files?.[0];
                if (file) void uploadMoment(file);
                change.target.value = "";
              }}
            />
          </label>
          <div className="mt-3 space-y-2">
            {moments.slice(0, 4).map((moment) => (
              <div
                key={String(moment.id)}
                className="flex items-center justify-between rounded-lg bg-subtle px-3 py-2 text-xs"
              >
                <span className="text-muted">
                  Moment {String(moment.id).slice(0, 8)}
                </span>
                <Badge
                  variant={
                    moment.status === "REJECTED"
                      ? "danger"
                      : moment.status === "PUBLISHED"
                        ? "success"
                        : "warning"
                  }
                >
                  {String(moment.status)}
                </Badge>
              </div>
            ))}
          </div>
          {gallery.map((collection) => (
            <section className="mt-4" key={String(collection.id)}>
              <h3 className="font-semibold">{String(collection.name)}</h3>
              <div className="grid grid-cols-2 gap-2">
                {(Array.isArray(collection.items) ? collection.items : []).map(
                  ({ moment }) => (
                    <figure key={moment.id}>
                      {/* eslint-disable-next-line @next/next/no-img-element -- authorized derivative redirect scoped to the guest */}
                      <img
                        loading="lazy"
                        className="aspect-square w-full rounded-lg object-cover"
                        alt={moment.caption || "Fotografie din galerie"}
                        src={`/api/v1/guest/moments/${moment.id}/preview?token=${encodeURIComponent(token)}`}
                      />
                      {moment.caption && (
                        <figcaption className="text-sm">
                          {moment.caption}
                        </figcaption>
                      )}
                    </figure>
                  ),
                )}
              </div>
            </section>
          ))}
          <p className="mt-3 text-xs text-faint">
            {gallery.reduce(
              (total, collection) =>
                total +
                (Array.isArray(collection.items) ? collection.items.length : 0),
              0,
            )}{" "}
            momente sunt publicate în galeria familiei.
          </p>
        </CardContent>
      </Card>
    </section>
  );
}

export function GuestOperationsCards({ operations }: { operations: GuestOperations }) {
  const seating = operations.seating ?? [];
  const transport = operations.transport ?? [];
  const accommodation = operations.accommodation ?? [];
  if (!seating.length && !transport.length && !accommodation.length)
    return <p className="text-sm text-muted">Nu sunt încă publicate alocări pentru familia ta.</p>;
  return (
    <Card data-testid="guest-operations">
      <CardHeader>
        <div>
          <CardTitle>Detaliile familiei tale</CardTitle>
          <CardDescription>Locurile, transportul și cazarea publicate pentru grupul tău.</CardDescription>
        </div>
        <Badge variant="success">Publicate</Badge>
      </CardHeader>
      <CardContent>
        {seating.length > 0 && (
          <section className="border-t border-line py-4 first:border-t-0 first:pt-0 last:pb-0">
            <p className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Armchair className="size-4 text-brand" />
              Locuri la masă
            </p>
            {seating.map((item, index) => (
              <p
                key={`${String(item.guestId)}-${index}`}
                className="mt-2 text-xs text-muted"
              >
                <span className="font-medium text-ink">
                  {String(item.guestName)}
                </span>{" "}
                · {String(item.tableLabel)}
                {item.seatLabel ? `, loc ${String(item.seatLabel)}` : ""}{" "}
                · {String(item.eventTitle)}
              </p>
            ))}
          </section>
        )}
        {transport.length > 0 && (
          <section className="border-t border-line py-4 first:border-t-0 first:pt-0 last:pb-0">
            <p className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Bus className="size-4 text-brand" />
              Transport
            </p>
            {transport.map((item, index) => (
              <div
                key={`${String(item.guestId)}-${index}`}
                className="mt-2 text-xs text-muted"
              >
                <p>
                  <span className="font-medium text-ink">
                    {String(item.guestName)}
                  </span>{" "}
                  · {String(item.routeName)}
                </p>
                <p>
                  {new Date(String(item.departureAt)).toLocaleString("ro-RO")} ·{" "}
                  {String(item.originName)} → {String(item.destinationName)}
                </p>
                {Boolean(item.pickupStop) && (
                  <p>Îmbarcare: {String(item.pickupStop)}</p>
                )}
              </div>
            ))}
          </section>
        )}
        {accommodation.length > 0 && (
          <section className="border-t border-line py-4 first:border-t-0 first:pt-0 last:pb-0">
            <p className="flex items-center gap-2 text-sm font-semibold text-ink">
              <BedDouble className="size-4 text-brand" />
              Cazare
            </p>
            {accommodation.map((item, index) => (
              <div
                key={`${String(item.guestId)}-${index}`}
                className="mt-2 text-xs text-muted"
              >
                <p>
                  <span className="font-medium text-ink">
                    {String(item.guestName)}
                  </span>{" "}
                  · {String(item.propertyName)}, {String(item.roomName)}
                </p>
                <p>
                  {String(item.checkInDate).slice(0, 10)} →{" "}
                  {String(item.checkOutDate).slice(0, 10)} ·{" "}
                  {String(item.propertyAddress)}
                </p>
              </div>
            ))}
          </section>
        )}
      </CardContent>
    </Card>
  );
}

async function sha256(file: File) {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    await file.arrayBuffer(),
  );
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
