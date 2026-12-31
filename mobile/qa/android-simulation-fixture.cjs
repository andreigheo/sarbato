"use strict";

// Private fixture only. No provider client, hosted URL, outgoing request or event.
// Persist only the starting state. Android performs all transitions via Nest.
const { readFileSync } = require("node:fs");
const { randomUUID } = require("node:crypto");
const { createRequire } = require("node:module");
const { resolve } = require("node:path");
const root = resolve(__dirname, "../..");
const api = createRequire(resolve(root, "apps/api/package.json"));
const guard = condition => { if (!condition) throw Error(); };

async function prepare() {
  const x = JSON.parse(readFileSync(0, "utf8"));
  const { userId, workspaceId, title, mode, ownerEmail } = x;
  guard(["signature", "payment"].includes(mode) && /^Forum[0-9a-f]{8}$/.test(title) &&
    /^a[0-9a-f]{6}@qa\.test$/.test(ownerEmail));
  for (const [k,v] of Object.entries(x)) {
    if (k.endsWith("Id")) guard(/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(v));
  }
  guard(userId && workspaceId);
  const env = api("dotenv").parse(readFileSync(resolve(root, ".env")));
  const url = new URL(env.DATABASE_URL);
  guard((env.NODE_ENV ?? "development") === "development" &&
    (env.DATABASE_PURPOSE ?? "persistent-runtime") === "persistent-runtime" &&
    url.protocol === "postgresql:" && url.hostname === "127.0.0.1" &&
    !url.hash && ["","?schema=public"].includes(url.search));
  const { DatabaseService } = api("./dist/common/database.service.js");
  const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
    DATABASE_URL:env.DATABASE_URL});
  await db.onModuleInit();
  const createdAt = { gte:new Date(Date.now() - 300000) };
  const expiresAt = new Date(Date.now() + 1800000);
  try {
    if (mode === "signature") {
      const { vendorId, vendorOrganizationId, vendorEmail, displayName } = x;
      guard(vendorId && vendorOrganizationId && vendorId !== userId && /^v[0-9a-f]{16}@qa\.test$/.test(vendorEmail)
        && /^AtelierQA[0-9a-f]{10}$/.test(displayName));
      await db.withContext({userId:vendorId,vendorOrganizationId}, async tx => {
        await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,displayName,
          createdById:vendorId,createdAt,status:"ACTIVE",deletedAt:null,contactEmail:vendorEmail}});
        guard(!(await tx.vendorProfile.count({where:{vendorOrganizationId}})));
      });
    }
    return await db.withContext({userId,workspaceId}, async tx => {
      await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdById:userId,createdAt,
        status:"ACTIVE",currency:"RON",deletedAt:null}});
      await tx.user.findFirstOrThrow({where:{id:userId,email:ownerEmail,createdAt}});
      guard(!(await tx.paymentRecord.count({where:{workspaceId}})) &&
        !(await tx.electronicSignatureEnvelope.count({where:{workspaceId}})));
      if (mode === "payment") {
        const { budgetItemId, paymentScheduleEntryId, retry } = x;
        guard(budgetItemId && paymentScheduleEntryId && typeof retry === "boolean");
        await tx.budgetItem.findFirstOrThrow({where:{id:budgetItemId,workspaceId,createdById:userId,
          createdAt,deletedAt:null,name:"Sonorizare",estimatedMinor:32000n,paidMinor:0n}});
        await tx.paymentScheduleEntry.findFirstOrThrow({where:{id:paymentScheduleEntryId,workspaceId,
          budgetItemId,createdAt,createdById:userId,name:"AvansSunet",currency:"RON",amountMinor:32000n,
          paidMinor:0n,bookingId:null,contractId:null,vendorOrganizationId:null,status:"UPCOMING",deletedAt:null}});
        const earlier = await tx.onlinePaymentCheckout.findMany({where:{workspaceId}});
        if (!retry) guard(!earlier.length);
        else guard(x.failedId && earlier.length === 1 && earlier[0].id === x.failedId &&
          earlier[0].createdById === userId && earlier[0].status === "FAILED" &&
          earlier[0].provider === "fake" && earlier[0].paymentScheduleEntryId === paymentScheduleEntryId);
        return (await tx.onlinePaymentCheckout.create({data:{workspaceId,paymentScheduleEntryId,budgetItemId,
          provider:"fake",providerCheckoutId:"fake-checkout-"+randomUUID(),status:"OPEN",
          amountMinor:32000n,currency:"RON",successReturnPath:"/budget",cancelReturnPath:"/budget",
          expiresAt,createdById:userId,idempotencyKey:randomUUID()}})).id;
      }
      const { vendorOrganizationId, contractId, contractVersionId, documentVersionId } = x;
      guard(contractId && contractVersionId && documentVersionId);
      const party = {workspaceId,vendorOrganizationId};
      const current = await tx.vendorContract.findFirstOrThrow({where:{...party,id:contractId,
        createdById:userId,createdAt,status:"DRAFT",signatureEnvelopeId:null,
        currentVersionNumber:1,agreedVersionId:null,electronicallySignedAt:null}});
      const version = await tx.vendorContractVersion.findFirstOrThrow({where:{...party,contractId,
        id:contractVersionId,createdById:userId,versionNumber:1,createdAt}});
      await tx.contractDocumentMaterialization.findFirstOrThrow({where:{...party,contractId,contractVersionId,
        documentVersionId,contractContentHash:version.contentHash,generatedAt:createdAt}});
      const envelopeId = randomUUID();
      await tx.electronicSignatureEnvelope.create({data:{...party,id:envelopeId,contractId,contractVersionId,
        documentVersionId,provider:"fake",providerEnvelopeId:"fake-envelope-"+envelopeId,signatureLevel:"TEST",
        createdById:userId,status:"SENT",sentAt:new Date(),expiresAt}});
      for (const [partyType,partyId,signer,nameSnapshot,emailSnapshot,signingOrder] of [
        ["WEDDING",workspaceId,userId,"Organizator QA",ownerEmail,1],
        ["VENDOR",vendorOrganizationId,x.vendorId,x.displayName,x.vendorEmail,2]]) {
        const id = randomUUID();
        await tx.electronicSignatureSigner.create({data:{...party,id,providerSignerId:id,envelopeId,
          partyType,partyId,userId:signer,nameSnapshot,emailSnapshot,signingOrder,status:"SENT"}});
      }
      const changed = await tx.vendorContract.updateMany({where:{...party,id:contractId,createdById:userId,status:"DRAFT",version:current.version,signatureEnvelopeId:null},
        data:{signaturePolicy:"ELECTRONIC_SIGNATURE",signatureEnvelopeId:envelopeId,version:{increment:1}}});
      guard(changed.count === 1);
      return envelopeId;
    });
  } finally { await db.onModuleDestroy(); }
}
prepare().then(id => process.stdout.write(id)).catch(error => {
  const code = /^P[0-9]{4}$/.test(error.code) ? error.code : "check";
  const line = error.stack?.match(/android-simulation-fixture[.]cjs:(\d+):/)?.[1] || "0";
  process.stdout.write("fixture-" + code + "-" + line);
  process.exitCode = 2;
});
