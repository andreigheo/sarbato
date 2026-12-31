const fs = require("node:fs");
const path = require("node:path");
const api = require("node:module").createRequire(path.resolve("apps/api/package.json"));
const env = api("dotenv").parse(fs.readFileSync(".env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,title,sourceFileName] = process.argv.slice(2);
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["", "?schema=public"].includes(url.search) || !/^Forum[0-9a-f]{8}$/.test(title)) process.exit(2);
const { DatabaseService } = api("./dist/common/database.service.js");
const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function verify() {
  await db.onModuleInit();
  try {
    await db.withContext({userId,workspaceId}, async tx => {
      const current = await tx.workspace.count({where:{id:workspaceId,title,createdById:userId,
        createdAt:{gte:new Date(Date.now() - 15*60*1000)}}});
      if (current !== 1) throw Error();
      const entries = await tx.guestImport.findMany({
        where:{workspaceId,createdById:userId,sourceFileName}, take:2,
        select:{backgroundJobId:true,status:true,sourceFileName:true}});
      const entry = entries[0];
      if (entries.length !== 1 || !/^QA[a-f0-9]{16}\.(?:csv|xlsx)$/.test(entry.sourceFileName)) throw Error();
      const job = await tx.backgroundJob.findFirstOrThrow({
        where:{id:entry.backgroundJobId,workspaceId,actorUserId:userId,userVisible:true},
        select:{errorCode:true,attempts:true,status:true,errorMessage:true}});
      const code = /^[A-Z0-9_]{1,100}$/.test(job.errorCode ?? "") ? job.errorCode : null;
      const location = job.errorMessage?.match(/open '([^']+)\/imports\/guest-imports\/[0-9a-f-]{36}\.(?:csv|xlsx)'/i)?.[1];
      const directory = location && path.isAbsolute(location) && location.endsWith("/ops")
        && path.relative(process.cwd(), location).split(path.sep).every(part => /^[a-z0-9_.-]+$/i.test(part) && part !== "..")
        ? path.relative(process.cwd(), location) : null;
      process.stdout.write(JSON.stringify({code,attempts:job.attempts,status:job.status,directory,
        importStatus:entry.status,missingInput:/ENOENT|no such file/i.test(job.errorMessage ?? "")}));
    });
  } finally { await db.onModuleDestroy(); }
}
verify().catch(() => process.exit(2));
