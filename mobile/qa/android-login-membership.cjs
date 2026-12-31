#!/usr/bin/env node
"use strict";

// Child of android-login-membership.py. No API main, request logger or worker.
const { readFileSync } = require("node:fs");
const { createRequire } = require("node:module");
const { Socket } = require("node:net");
const { resolve } = require("node:path");
const root = resolve(__dirname, "../..");
const api = createRequire(resolve(root, "apps/api/package.json"));
const host = "127.0.0.1";
const [fd, channel, port] = process.argv.slice(2).map(Number);
const fail = () => process.exit(1);
if (process.argv.length !== 5 || ![fd, channel, port].every(Number.isInteger) ||
    fd < 3 || channel < 3 || fd === channel || port < 1024 || port > 65535 || port === 4000) fail();

const parent = new Socket({ fd: channel, readable: true, writable: true });
let app;
let closing = false;
async function stop() {
  if (closing) return;
  closing = true;
  setTimeout(fail, 4000);
  try {
    if (app) await app.close();
    process.exit(0);
  } catch {
    fail();
  }
}
parent.on("end", stop).on("error", stop);
parent.resume();
process.once("SIGTERM", stop);
process.once("SIGINT", stop);
// Long UI journeys launch a private child. The control socket still closes it on parent exit.
const duration = process.env.SARBATO_QA_JOURNEY;
setTimeout(stop, duration === "conference-full" ? 1_800_000 : duration === "1" ? 720_000 : 240_000);

function localUrl(value, protocol) {
  const url = new URL(value);
  if (url.protocol !== protocol || url.hostname !== host || url.hash) fail();
  return url;
}

const isolated = Object.keys(process.env).some(k => /^SARBATO_QA_(DATABASE|STORAGE)_/.test(k));
function isolatedEnvironment() {
  const config = require("./android-isolated-config.cjs");
  const { SARBATO_QA_STORAGE_PORT: port, SARBATO_QA_STORAGE_USER: user,
          SARBATO_QA_STORAGE_KEY: key } = process.env;
  if (!/^[1-9]\d{3,4}$/.test(port) || Number(port)>65535 || port==="59000" ||
      !/^qa[a-f0-9]{16}$/.test(user) || !/^[a-f0-9]{40}$/.test(key)) fail();
  const endpoint = "http://127.0.0.1:" + port;
  const secret = () => require("node:crypto").randomBytes(32).toString("hex");
  Object.assign(process.env, config(), {
    WEB_URL:"http://127.0.0.1:3000", API_URL:"http://127.0.0.1:" + process.argv[4],
    BIND_HOST:host, PORT:process.argv[4], LOG_LEVEL:"silent",
    SESSION_SECRET:secret(), MFA_ENCRYPTION_KEY:secret(), OUTBOX_ENCRYPTION_KEY:secret(),
    STORAGE_PURPOSE:"integration", OBJECT_STORAGE_PROVIDER:"minio",
    OBJECT_STORAGE_BUCKET:"android-" + user, OBJECT_STORAGE_ACCESS_KEY:user, OBJECT_STORAGE_SECRET_KEY:key,
    OBJECT_STORAGE_ENDPOINT:endpoint, OBJECT_STORAGE_PUBLIC_ENDPOINT:endpoint,
    EMAIL_FROM:"qa@example.test", EMAIL_PROVIDER:"console", SMTP_HOST:host, SMTP_PORT:"1",
    REDIS_URL:"redis://127.0.0.1:1", CLAMAV_HOST:host, CLAMAV_PORT:"1",
    OTEL_TRACING_ENABLED:"false", OTEL_SDK_DISABLED:"true", AWS_EC2_METADATA_DISABLED:"true"
  });
  return api("@weddingos/config").parseApiEnvironment(process.env);
}

function configure() {
  // Only runtime settings from the repository's development file. No owner
  // DB access, optional remote services, proxy settings or Node options.
  const source = api("dotenv").parse(readFileSync(resolve(root, ".env")));
  const keys = [
    "NODE_ENV", "WEB_URL", "API_URL", "DATABASE_URL", "DATABASE_PURPOSE", "STORAGE_PURPOSE",
    "SESSION_SECRET", "SESSION_COOKIE_NAME", "CSRF_ENFORCEMENT", "MFA_ENCRYPTION_KEY",
    "EMAIL_PROVIDER", "EMAIL_FROM", "SMTP_HOST", "SMTP_PORT", "REDIS_URL",
    "OUTBOX_ENCRYPTION_KEY", "OUTBOX_ENCRYPTION_KEY_ID", "OUTBOX_DECRYPTION_KEYS",
    "OBJECT_STORAGE_PROVIDER", "OBJECT_STORAGE_ENDPOINT", "OBJECT_STORAGE_PUBLIC_ENDPOINT",
    "OBJECT_STORAGE_BUCKET", "OBJECT_STORAGE_REGION", "OBJECT_STORAGE_ACCESS_KEY",
    "OBJECT_STORAGE_SECRET_KEY", "OBJECT_STORAGE_FORCE_PATH_STYLE", "CLAMAV_HOST",
  ];
  for (const key of keys) {
    if (source[key] !== undefined) process.env[key] = source[key];
  }
  process.env.LOG_LEVEL = "silent";
  const env = api("@weddingos/config").parseApiEnvironment(process.env);
  if (env.NODE_ENV !== "development" || env.DATABASE_PURPOSE !== "persistent-runtime" ||
      env.STORAGE_PURPOSE !== "persistent-runtime" || env.WEB_URL !== "http://127.0.0.1:3000" ||
      env.EMAIL_PROVIDER !== "smtp" || env.SMTP_HOST !== host || env.SMTP_PORT !== 1025 ||
      env.CLAMAV_HOST !== host || !env.CSRF_ENFORCEMENT || env.OBJECT_STORAGE_PROVIDER !== "minio" ||
      !env.OBJECT_STORAGE_FORCE_PATH_STYLE) fail();
  const database = localUrl(env.DATABASE_URL, "postgresql:");
  if (database.search && database.search !== "?schema=public") fail();
  localUrl(env.API_URL, "http:");
  localUrl(env.REDIS_URL, "redis:");
  localUrl(env.OBJECT_STORAGE_ENDPOINT, "http:");
  localUrl(env.OBJECT_STORAGE_PUBLIC_ENDPOINT, "http:");
  Object.assign(process.env, {
    BIND_HOST: host, PORT: String(port), API_URL: "http://" + host + ":" + port,
    // The local worker resolves the default path relative to apps/worker.
    // Both sides must read the same generated imports and export artifacts.
    ARTIFACT_ROOT: resolve(root, "apps/worker/ops/artifacts/activity-exports"),
    OTEL_TRACING_ENABLED: "false", OTEL_SDK_DISABLED: "true",
    AWS_EC2_METADATA_DISABLED: "true", DEBUG: "",
  });
  return env;
}

async function checkLocalStorage(env) {
  // Use the project's configured MinIO provider for local signed PUTs.
  // Fail before bootstrapping Nest if the dedicated bucket isn't available.
  const { S3Client, HeadBucketCommand } = api("@aws-sdk/client-s3");
  const storage = new S3Client({
    region: env.OBJECT_STORAGE_REGION, endpoint: env.OBJECT_STORAGE_ENDPOINT,
    forcePathStyle: true, maxAttempts: 1,
    credentials: {
      accessKeyId: env.OBJECT_STORAGE_ACCESS_KEY,
      secretAccessKey: env.OBJECT_STORAGE_SECRET_KEY,
    },
  });
  try {
    await storage.send(new HeadBucketCommand({ Bucket: env.OBJECT_STORAGE_BUCKET }));
  } finally { storage.destroy(); }
}

// M244 only. Hold two Android reads before routing. Never alter a response or
// record request headers, payloads, user identifiers or cookie values.
function catalogLoading(app) {
  const dir = process.env.SARBATO_QA_M244_GATE;
  if (dir === undefined) return;
  const fs = require("node:fs");
  if (process.env.SARBATO_QA_JOURNEY !== "1" || process.env.BIND_HOST !== host ||
      process.env.API_URL !== "http://" + host + ":" + port ||
      !/^\/tmp\/sarbato-m244-[a-z0-9_]{8}$/.test(dir)) fail();
  const info = fs.lstatSync(dir);
  if (!info.isDirectory() || info.uid !== process.getuid() || (info.mode & 0o777) !== 0o700 ||
      fs.readdirSync(dir).length !== 0) fail();
  let count = 0;
  app.use((req, res, next) => {
    if (count >= 2 || req.method !== "GET" || req.originalUrl !== "/api/v1/me/invitation-favorites" ||
        req.socket.remoteAddress !== host || req.socket.localPort !== port ||
        !/^[0-9a-f-]{36}$/.test(req.headers["x-correlation-id"] || "")) return next();
    const prefix = dir + "/" + (++count) + "-";
    const mark = name => fs.writeFileSync(prefix + name, "", { flag: "wx", mode: 0o600 });
    mark("waiting");
    const deadline = performance.now() + 10000;
    const timer = setInterval(() => {
      const released = fs.existsSync(prefix + "release");
      if (!released && performance.now() < deadline) return;
      clearInterval(timer);
      if (!released) mark("timeout");
      res.once("finish", () => mark(res.statusCode === 200 ? "ok" : "failed"));
      next();
    }, 40);
    res.once("close", () => clearInterval(timer));
  });
}

async function main() {
  if (isolated) isolatedEnvironment();
  else await checkLocalStorage(configure());
  api("reflect-metadata");
  const { NestFactory } = api("@nestjs/core");
  const { AppModule } = api("./dist/app.module.js");
  const { ProblemFilter } = api("./dist/common/problem.filter.js");
  app = await NestFactory.create(AppModule, { logger: false, abortOnError: false, rawBody: true });
  app.use(api("cookie-parser")());
  catalogLoading(app);
  app.useGlobalFilters(new ProblemFilter());
  // Inherit the parent's already bound TCP socket. No close/rebind race.
  if (isolated) {
    await app.init();
    await require("./android-isolated-config.cjs").verify(app.get(api("./dist/common/database.service.js").DatabaseService));
  }
  await app.listen({ fd });
  const address = app.getHttpServer().address();
  if (address.address !== host || address.port !== port) fail();
  parent.write(JSON.stringify({ pid: process.pid, host: address.address, port: address.port }) + "\n");
}

main().catch(fail);
