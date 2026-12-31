// Local integration fixture following apps/api/test/slice-5.integration-spec.ts.
// A fresh QA workspace only. No checkout, provider, network or payment method.
const fs = require("node:fs");
const path = require("node:path");
const api = path.resolve(__dirname, "../../apps/api");
const apiRequire = require("node:module").createRequire(path.join(api, "package.json"));
const isolated = "SARBATO_QA_DATABASE_URL" in process.env || "SARBATO_QA_DATABASE_INSTANCE" in process.env;
const config = require("./android-isolated-config.cjs");
const env = isolated ? config() : apiRequire("dotenv").parse(fs.readFileSync(path.resolve(api, "../../.env")));
const url = new URL(env.DATABASE_URL);
const [mode, userId, workspaceId, planKey, title] = process.argv.slice(2);
if ((!isolated && ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime")) ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["", "?schema=public"].includes(url.search) ||
    !["start", "finish"].includes(mode) || !["PLUS", "PRO"].includes(planKey) ||
    !/^Forum[0-9a-f]{8}$/.test(title)) process.exit(2);
const { DatabaseService } = apiRequire("./dist/common/database.service.js");
const db = new DatabaseService(isolated ? env : {NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function run() {
  await db.onModuleInit();
  try {
    if (isolated) await config.verify(db);
    await db.withContext({userId,workspaceId}, async tx => {
      const start = mode === "start";
      const provider = "android-integration-test";
      const now = new Date();
      const last = new Date(+now - (start ? 120000 : 3600000));
      const where = {
        workspaceId, createdById:userId, updatedById:userId, createdAt:{gte:last},
        workspace:{title}, providerCustomerId:null, providerSubscriptionId:null, providerPriceId:null,
        ...(start ? {planKey:"FREE",status:"FREE",provider:null,currentPeriodEnd:null,version:1}
                  : {planKey,status:"ACTIVE",provider,version:2}),
      };
      const data = start ? {planKey,status:"ACTIVE",provider,currentPeriodStart:now,currentPeriodEnd:new Date(+now+1800000)}
                         : {planKey:"FREE",status:"FREE",provider:null,currentPeriodStart:null,currentPeriodEnd:null};
      const saved = await tx.workspaceSubscription.updateMany({where,data:{...data,version:{increment:1}}});
      if (saved.count !== 1) throw Error();
    });
  } finally { await db.onModuleDestroy(); }
  process.stdout.write("ok");
}
run().catch(() => process.exit(2));
