import type { Prisma } from "@weddingos/database";

// Resolve names once per batch, including events written before actorName was
// populated. Never expose a cross-workspace account identifier or email.
export async function activityActors(
  tx: Prisma.TransactionClient,
  workspaceId: string,
  rows: readonly { actorUserId: string | null }[],
) {
  const ids = [
    ...new Set(
      rows.flatMap((row) => (row.actorUserId ? [row.actorUserId] : [])),
    ),
  ];
  const actors = new Map<string, { id: string; name: string }>();
  if (!ids.length) return actors;
  const members = await tx.workspaceMembership.findMany({
    where: { workspaceId, status: "ACTIVE", userId: { in: ids } },
    select: {
      id: true,
      userId: true,
      user: {
        select: { profile: { select: { firstName: true, lastName: true } } },
      },
    },
  });
  for (const member of members) {
    const profile = member.user.profile;
    const name = [profile?.firstName, profile?.lastName]
      .filter(Boolean)
      .join(" ");
    actors.set(member.userId, { id: member.id, name: name || "Membru" });
  }
  return actors;
}
