import { expect, it, vi } from "vitest";
import { InvitationCampaignService } from "../src/guests/invitation-campaign.service";

it("aggregates a full campaign page in one query, excluding the lookahead row", async () => {
  const rows = Array.from({ length: 51 }, (_, index) => ({
    id: String(index),
    workspaceId: "workspace",
    purpose: "INVITATION",
    status: "DRAFT",
    channel: "EMAIL",
    createdAt: new Date(),
    updatedAt: new Date(),
    scheduledAt: null,
    startedAt: null,
    completedAt: null,
  }));
  const groupBy = vi.fn(async () => [
    { campaignId: "0", status: "SENT", _count: 2 },
    { campaignId: "0", status: "QUEUED", _count: 3 },
    { campaignId: "49", status: "SENT", _count: 1 },
  ]);
  const tx = {
    campaign: { findMany: async () => rows },
    campaignRecipient: { groupBy },
  };
  const deps = [
    {
      withContext: (_ctx: unknown, run: (db: typeof tx) => unknown) => run(tx),
    },
    {},
    {},
  ] as unknown as ConstructorParameters<typeof InvitationCampaignService>;
  const page = await new InvitationCampaignService(...deps).campaigns(
    "owner",
    "workspace",
  );
  expect(groupBy).toHaveBeenCalledTimes(1);
  expect(groupBy).toHaveBeenCalledWith({
    by: ["campaignId", "status"],
    where: {
      workspaceId: "workspace",
      campaignId: { in: rows.slice(0, 50).map((row) => row.id) },
    },
    _count: true,
  });
  expect(page.nextCursor).toBe("49");
  expect(page.items).toHaveLength(50);
  expect(page.items[0]?.statistics).toEqual({
    total: 5,
    byStatus: { sent: 2, queued: 3 },
  });
  expect(page.items[1]?.statistics).toEqual({ total: 0, byStatus: {} });
  expect(page.items[49]?.statistics.total).toBe(1);
});
