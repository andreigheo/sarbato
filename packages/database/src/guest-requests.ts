import type { Prisma } from "@prisma/client";

// A household can have submissions for multiple published revisions.
// A new form alone does not cancel seats. A later submission supersedes earlier answers.
export async function activeResponses(
  tx: Prisma.TransactionClient,
  workspaceId: string,
  submissionId?: string,
) {
  const submissions = await tx.rsvpSubmission.findMany({
    where: { workspaceId },
    orderBy: [
      { lastModifiedAt: "desc" },
      { submittedAt: "desc" },
      { createdAt: "desc" },
      { id: "desc" },
    ],
    distinct: ["householdId"],
    select: { id: true, householdId: true },
  });
  const ids = submissions
    .filter((s) => !submissionId || s.id === submissionId)
    .map((s) => s.id);
  if (!ids.length) return [];
  const events = await tx.weddingEvent.findMany({
    where: {
      workspaceId,
      guestVisible: true,
      rsvpEnabled: true,
      deletedAt: null,
      status: { not: "CANCELLED" },
    },
    select: { id: true },
  });
  return tx.guestEventResponse.findMany({
    where: {
      workspaceId,
      submissionId: { in: ids },
      weddingEventId: { in: events.map((e) => e.id) },
    },
    orderBy: [{ respondedAt: "desc" }, { id: "desc" }],
  });
}

// Worker delivery and on-demand reconciliation must yield the same state.
// Existing organizer decisions, allocation status and unchanged timestamps survive retries.
export async function reconcileGuestRequests(
  tx: Prisma.TransactionClient,
  workspaceId: string,
  submissionId?: string,
) {
  const responses = await activeResponses(tx, workspaceId, submissionId);
  const guestIds = [...new Set(responses.map((row) => row.guestId))];
  const scope = { workspaceId, guestId: { in: guestIds } };
  const guests = await tx.guest.findMany({
    where: { workspaceId, id: { in: guestIds } },
    select: {
      id: true,
      householdId: true,
      status: true,
      needsTransport: true,
      needsAccommodation: true,
    },
  });
  const byId = new Map(guests.map((g) => [g.id, g]));
  const transport = await tx.transportRequest.findMany({ where: scope });
  const stays = await tx.accommodationRequest.findMany({ where: scope });
  const trips = new Map(
    transport.map((r) => [r.guestId + ":" + r.weddingEventId, r]),
  );
  const rooms = new Map(stays.map((r) => [r.guestId, r]));
  const confirmed = new Set<string>();
  const seen = new Set<string>();
  const sources = new Map<string, string>();
  let transportRequests = 0,
    accommodationRequests = 0,
    staleAssignments = 0;
  for (const response of responses) {
    const { guestId, weddingEventId } = response;
    const guest = byId.get(guestId);
    const key = guestId + ":" + weddingEventId;
    if (!guest || seen.has(key)) continue;
    seen.add(key);
    if (!sources.has(guestId)) sources.set(guestId, response.submissionId);
    const attending =
      guest.status === "ACTIVE" && response.attendance === "CONFIRMED";
    if (attending) confirmed.add(guestId);
    else if (submissionId) {
      const result = await tx.guestSeatingAssignment.updateMany({
        where: { workspaceId, guestId, weddingEventId, status: "ACTIVE" },
        data: { status: "CONFLICT", version: { increment: 1 } },
      });
      staleAssignments += result.count;
    }
    const requested = attending && guest.needsTransport;
    if (requested) transportRequests++;
    const current = trips.get(key);
    if (
      current?.organizerOverride ||
      current?.requested === requested ||
      (!current && !requested && !submissionId)
    )
      continue;
    const data = {
      requested,
      status: requested ? ("REQUESTED" as const) : ("DECLINED" as const),
      sourceSubmissionId: response.submissionId,
    };
    if (current)
      await tx.transportRequest.updateMany({
        where: {
          id: current.id,
          organizerOverride: false,
          requested: !requested,
        },
        data: { ...data, version: { increment: 1 } },
      });
    else
      await tx.transportRequest.createMany({
        data: [
          {
            workspaceId,
            guestId,
            weddingEventId,
            householdId: guest.householdId,
            ...data,
          },
        ],
        skipDuplicates: true,
      });
  }
  for (const guest of guests) {
    const guestId = guest.id;
    const requested = confirmed.has(guestId) && guest.needsAccommodation;
    if (requested) accommodationRequests++;
    const current = rooms.get(guestId);
    if (
      current?.organizerOverride ||
      current?.requested === requested ||
      (!current && !requested && !submissionId)
    )
      continue;
    const data = {
      requested,
      status: requested ? ("REQUESTED" as const) : ("DECLINED" as const),
      sourceSubmissionId: sources.get(guestId)!,
    };
    if (current)
      await tx.accommodationRequest.updateMany({
        where: {
          id: current.id,
          organizerOverride: false,
          requested: !requested,
        },
        data: { ...data, version: { increment: 1 } },
      });
    else
      await tx.accommodationRequest.createMany({
        data: [
          { workspaceId, guestId, householdId: guest.householdId, ...data },
        ],
        skipDuplicates: true,
      });
  }
  return { transportRequests, accommodationRequests, staleAssignments };
}
