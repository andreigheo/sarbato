"use strict";
// M176–177, stdin JSON only. Set verifyOnly:true to audit the original history
// after correcting a guest or creating a second, unscheduled draft in Android.
const { readFileSync } = require("node:fs");
const { createRequire } = require("node:module");
const { resolve } = require("node:path");
const config = require("./android-isolated-config.cjs");
const api = createRequire(resolve(__dirname, "../../apps/api/package.json"));
const { DatabaseService } = api("./dist/common/database.service.js");

const states = ["FAILED", "OPENED", "DELIVERED"];
const addresses = ["ana@qa.test", "ioan@qa.test", "dana@qa.test"];
const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/;
function ensure(value) {
  if (!value) throw Error("Unexpected synthetic campaign fixture");
}

async function guard(tx, workspaceId) {
  // Creating a normal draft through Nest records campaign.created.v1.
  // Neither that audit event nor an existing onboarding event is a send.
  ensure(!await tx.guestAccessGrant.count({ where: { workspaceId } }));
  ensure(!await tx.campaign.count({ where: { workspaceId, OR: [
    { scheduledAt: { not: null } }, { backgroundJobId: { not: null } },
    { status: { notIn: ["DRAFT", "PARTIAL"] } },
  ] } }));
  ensure(!await tx.outboxMessage.count({ where: { workspaceId, eventName: { in: [
    "campaign.scheduled.v1", "campaign.send_requested.v1", "campaign.recipient_delivery_requested.v1",
  ] } } }));
  ensure(!await tx.backgroundJob.count({ where: { workspaceId, OR: [
    { type: { startsWith: "campaign." } }, { deduplicationKey: { startsWith: "campaign-" } },
  ] } }));
  return [
    await tx.backgroundJob.count({ where: { workspaceId } }),
    await tx.outboxMessage.count({ where: { workspaceId } }),
  ];
}

async function run() {
  const { userId, workspaceId, campaignId, versionId, recipients, verifyOnly = false } =
    JSON.parse(readFileSync(0, "utf8"));
  ensure(typeof verifyOnly === "boolean" && Array.isArray(recipients) && recipients.length === 3);
  const ids = [userId, workspaceId, campaignId, versionId];
  for (const [i, recipient] of recipients.entries()) {
    ensure(recipient.address === addresses[i]);
    ids.push(recipient.id, recipient.householdId, recipient.guestId);
  }
  ensure(ids.every(id => typeof id === "string" && uuid.test(id)) && new Set(ids).size === ids.length);
  const db = new DatabaseService(config());
  try {
    await db.onModuleInit();
    await db.withContext({ userId, workspaceId }, async tx => {
      await config.verify(tx);
      const owner = await tx.user.findUniqueOrThrow({ where: { id: userId }, select: { email: true } });
      ensure(/^a[0-9a-f]{6}@qa\.test$/.test(owner.email));
      ensure(await tx.workspace.count({ where: { id: workspaceId, createdById: userId, status: "ACTIVE", deletedAt: null } }) === 1);
      const site = await tx.invitationSite.findFirstOrThrow({ where: {
        workspaceId, accessPolicy: "TOKEN_ONLY", publishedVersionId: versionId, status: "PUBLISHED",
      } });
      const scope = { workspaceId, id: campaignId, invitationVersionId: versionId, createdById: userId,
        name: "RezultatLocal", purpose: "INVITATION", channel: "EMAIL", scheduledAt: null, backgroundJobId: null };
      const campaign = await tx.campaign.findFirstOrThrow({ where: scope });
      ensure(campaign.audienceFilter && Object.keys(campaign.audienceFilter).length === 0);
      const before = await guard(tx, workspaceId);
      ensure(await tx.invitationRecipient.count({ where: { workspaceId } }) === recipients.length);
      const history = [];
      for (const [i, {id, householdId, guestId, address}] of recipients.entries()) {
        const recipient = await tx.invitationRecipient.findFirstOrThrow({ where: {
          workspaceId, id, householdId, guestId: null, invitationSiteId: site.id, invitationVersionId: versionId,
          invitationVariantId: null, status: "READY", revokedAt: null, openedAt: null, lastAccessedAt: null,
        } });
        const group = await tx.household.findFirstOrThrow({ where: { workspaceId, id: householdId, deletedAt: null } });
        ensure(!group.primaryGuestId || group.primaryGuestId === guestId);
        const members = await tx.guest.findMany({ where: { workspaceId, householdId, deletedAt: null } });
        ensure(members.length === 1 && members[0].id === guestId && !members[0].isChild && members[0].status === "ACTIVE");
        if (!verifyOnly || i !== 0) ensure(members[0].emailNormalized === address);
        const createdAt = new Date(campaign.createdAt.getTime() + i);
        history.push({
          campaignId, workspaceId, invitationRecipientId: id, householdId, guestId: null, address,
          personalizationSnapshot: recipient.personalizationSnapshot, dedupeKey: campaignId + ":" + id + ":EMAIL",
          status: states[i], createdAt, queuedAt: createdAt, sentAt: i === 0 ? null : createdAt,
          deliveredAt: i === 0 ? null : createdAt, openedAt: i === 1 ? createdAt : null,
          failedAt: i === 0 ? createdAt : null, failureCode: i === 0 ? "QA_ADDRESS_REFUSED" : null,
        });
      }
      if (!verifyOnly) {
        ensure(await tx.campaign.count({ where: { workspaceId } }) === 1);
        ensure(!await tx.campaignRecipient.count({ where: { workspaceId } }));
        const completedAt = new Date();
        ensure(completedAt >= history[2].createdAt);
        // Never call a campaign transition. Only populate the two read models
        // used by the campaign detail, statistics and recipient endpoints.
        const changed = await tx.campaign.updateMany({
          where: { ...scope, status: "DRAFT", version: 1, startedAt: null, completedAt: null },
          data: { status: "PARTIAL", version: { increment: 1 }, startedAt: campaign.createdAt, completedAt },
        });
        ensure(changed.count === 1);
        ensure((await tx.campaignRecipient.createMany({ data: history })).count === 3);
      }
      ensure(await tx.campaign.count({ where: { ...scope, status: "PARTIAL", version: 2,
        startedAt: { not: null }, completedAt: { not: null } } }) === 1);
      const deliveries = await tx.campaignRecipient.findMany({ where: { workspaceId }, orderBy: { createdAt: "asc" } });
      ensure(deliveries.length === 3);
      for (const [i, row] of deliveries.entries()) {
        ensure(row.providerMessageId === null && row.invitationVariantVersionId === null && row.version === 1);
        for (const [key, expected] of Object.entries(history[i])) {
          if (key !== "personalizationSnapshot") ensure(JSON.stringify(row[key]) === JSON.stringify(expected));
        }
      }
      const after = await guard(tx, workspaceId);
      ensure(before.every((count, i) => after[i] === count));
    });
  } finally {
    await db.onModuleDestroy();
  }
  process.stdout.write(JSON.stringify({ ok: true }));
}

// Keep identifiers, addresses, environment values and database errors out of QA logs.
run().catch(() => { process.exitCode = 2; });
