#!/usr/bin/env node
"use strict";

// M018. One request to the existing API dist, without bootstrapping AppModule.
const { createRequire } = require("node:module");
const { join } = require("node:path");
const api = createRequire(join(__dirname, "../../apps/api/package.json"));
const host = "127.0.0.1";
const route = "/api/v1/auth/magic-link-requests";

function fail() {
  process.exit(1);
}

if (process.argv.length !== 2) fail();
setTimeout(fail, 90_000);
process.env.OTEL_TRACING_ENABLED = "false";
process.env.OTEL_SDK_DISABLED = "true";
process.env.DEBUG = "";

async function main() {
  api("reflect-metadata");
  const { Module } = api("@nestjs/common");
  const { APP_GUARD, NestFactory } = api("@nestjs/core");
  const { ExpressAdapter } = api("@nestjs/platform-express");
  const { ThrottlerModule, ThrottlerGuard } = api("@nestjs/throttler");
  const { AuthController } = api("./dist/auth/auth.controller.js");
  const { AuthService } = api("./dist/auth/auth.service.js");
  const { SessionService } = api("./dist/auth/session.service.js");
  const { DatabaseService } = api("./dist/common/database.service.js");
  const { AsyncService } = api("./dist/async/async.service.js");
  const { AuditService } = api("./dist/audit/audit.service.js");
  const { SecurityDetectionService } = api("./dist/common/security-detection.service.js");
  const { API_ENVIRONMENT } = api("./dist/common/environment.module.js");
  const { ProblemFilter } = api("./dist/common/problem.filter.js");
  const { RequestContextMiddleware } = api("./dist/common/request-context.middleware.js");

  // The disabled branch exits before account lookup. Resolve injection tokens
  // only, with no database, session, queue, audit or delivery methods available.
  const unused = [DatabaseService, SessionService, AsyncService, AuditService, SecurityDetectionService];
  class DisabledModule {}
  Module({
    imports: [ThrottlerModule.forRoot([{ name: "default", ttl: 60_000, limit: 120 }])],
    controllers: [AuthController],
    providers: [
      AuthService,
      { provide: API_ENVIRONMENT, useValue: Object.freeze({ FEATURE_MAGIC_LINK_ENABLED: false }) },
      { provide: APP_GUARD, useClass: ThrottlerGuard },
      ...unused.map(provide => ({ provide, useValue: Object.freeze({}) })),
    ],
  })(DisabledModule);
  const app = await NestFactory.create(DisabledModule, new ExpressAdapter(), {
    logger: false, abortOnError: false,
  });
  app.useGlobalFilters(new ProblemFilter());
  const context = new RequestContextMiddleware();
  let received = false;
  app.use((req, res, next) => {
    if (received || req.socket.remoteAddress !== host || req.method !== "POST" ||
        req.url !== route || req.headers.cookie || req.headers.authorization) return fail();
    received = true;
    res.once("finish", () => {
      if (res.statusCode !== 501 || res.hasHeader("Set-Cookie") ||
          !String(res.getHeader("Content-Type")).startsWith("application/problem+json")) return fail();
      app.close().then(() => process.exit(0), fail);
    });
    context.use(req, res, next);
  });
  await app.listen(0, host);
  const { address, port } = app.getHttpServer().address();
  if (address !== host || port === 4000) return fail();
  console.log(JSON.stringify({ port }));
}

main().catch(fail);
