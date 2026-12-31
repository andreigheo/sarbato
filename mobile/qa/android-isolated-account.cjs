// Initial test fixture only, on a fresh isolated cluster. No email worker.
// Android and the test driver both use the real Nest login endpoint.
const {createRequire} = require("node:module");
const api = createRequire(require("node:path").resolve(__dirname, "../../apps/api/package.json"));
const config = require("./android-isolated-config.cjs");
const {DatabaseService} = api("./dist/common/database.service.js");
const {hash, Algorithm} = api("@node-rs/argon2");
async function run() {
  const [email, password] = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
  if (!/^a[0-9a-f]{6}@qa\.test$/.test(email) || !/^Test9[0-9a-f]{16}$/.test(password)) throw Error();
  const db = new DatabaseService(config());
  await db.onModuleInit();
  try {
    await config.verify(db);
    if (await db.user.count() || await db.vendorProfile.count()) throw Error();
    const passwordHash = await hash(password, {algorithm:Algorithm.Argon2id, memoryCost:19456, timeCost:2, parallelism:1});
    const user = await db.user.create({data:{
      email, emailVerifiedAt:new Date(), acceptedTermsAt:new Date(), acceptedTermsVersion:"2026-07-18",
      marketingConsent:false, profile:{create:{firstName:"Test",lastName:"Mobil"}},
      identities:{create:{provider:"PASSWORD",passwordHash}},
      preference:{create:{registrationIntent:"EVENT_ORGANIZER"}},
      notificationPreference:{create:{marketingEmail:false}}
    }});
    process.stdout.write(user.id);
  } finally { await db.onModuleDestroy(); }
}
run().catch(() => process.exit(2));
