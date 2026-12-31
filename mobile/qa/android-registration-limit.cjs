#!/usr/bin/env node
"use strict";

// M003: node mobile/qa/android-registration-limit.cjs
// M006: node mobile/qa/android-registration-limit.cjs --resend
// M007: node mobile/qa/android-registration-limit.cjs --code-verify
// Use the existing API dist. Never import main/AppModule or bootstrap a database.
const { createRequire } = require("node:module");
const { request } = require("node:http");
const { join } = require("node:path");
const { randomUUID } = require("node:crypto");
const api = createRequire(join(__dirname, "../../apps/api/package.json"));
const host = "127.0.0.1";
const resend = process.argv[2] === "--resend";
const codeVerify = process.argv[2] === "--code-verify";
const path = codeVerify ? "/api/v1/auth/email-verifications"
  : resend ? "/api/v1/auth/email-verification-requests" : "/api/v1/auth/registrations";
const limit = codeVerify ? 30 : resend ? 3 : 20;
const requiredField = resend || codeVerify ? "email" : "acceptedTermsVersion";
// An empty object fails the code/token refinement without an email field error.
const warmupBody = codeVerify ? JSON.stringify({ email: "invalid", code: "000000" }) : "{}";
const warmupKey = randomUUID();
let ready = false;
let expiry;

// A hard process deadline also closes idle connections and pending throttler timers.
setTimeout(() => process.exit(ready ? 0 : 1), 118_000);
process.env.OTEL_TRACING_ENABLED = "false";
process.env.OTEL_SDK_DISABLED = "true";
process.env.DEBUG = "";

function fail() {
  // Never emit exceptions, request bodies, headers or configuration.
  process.exit(1);
}

function warmup(port, remaining) {
  return new Promise((resolve, reject) => {
    const req = request({
      host, port, path, method: "POST", agent: false, signal: AbortSignal.timeout(3000),
      headers: { "Content-Type": "application/json", "X-M003-Warmup": warmupKey },
    }, (res) => {
      let data = "";
      res.setEncoding("utf8");
      res.on("data", (chunk) => { data += chunk; });
      res.on("error", reject);
      res.on("end", () => {
        const headers = res.headers;
        if (res.statusCode !== 400 ||
            !headers["content-type"]?.startsWith("application/problem+json") ||
            headers["x-ratelimit-limit"] !== String(limit) ||
            headers["x-ratelimit-remaining"] !== String(remaining)) return reject();
        const reset = Number(headers["x-ratelimit-reset"]);
        if (!Number.isInteger(reset) || reset < 1 || reset > 60) return reject();
        try {
          const problem = JSON.parse(data);
          if (problem.code !== "VALIDATION_FAILED" || !problem.fieldErrors?.[requiredField])
            return reject();
          resolve(reset);
        } catch {
          reject();
        }
      });
    });
    req.on("error", reject);
    req.end(warmupBody);
  });
}

async function main() {
  api("reflect-metadata");
  const { Module } = api("@nestjs/common");
  const { APP_GUARD, NestFactory } = api("@nestjs/core");
  const { ExpressAdapter } = api("@nestjs/platform-express");
  const { ThrottlerModule, ThrottlerGuard } = api("@nestjs/throttler");
  const { AuthController } = api("./dist/auth/auth.controller.js");
  const { AuthService } = api("./dist/auth/auth.service.js");
  const { SessionService } = api("./dist/auth/session.service.js");
  const { ProblemFilter } = api("./dist/common/problem.filter.js");
  const { RequestContextMiddleware } = api("./dist/common/request-context.middleware.js");

  class LimitModule {}
  Module({
    // Same default as AppModule. The real @Throttle on the controller sets the route limit.
    // forRoot creates a fresh in-memory ThrottlerStorageService in this process.
    imports: [ThrottlerModule.forRoot([{ name: "default", ttl: 60_000, limit: 120 }])],
    controllers: [AuthController],
    providers: [
      { provide: APP_GUARD, useClass: ThrottlerGuard },
      // Only resolve DI tokens. If anything gets past validation and the guard,
      // terminate without producing a response or performing account operations.
      { provide: AuthService, useValue: Object.freeze({
        register: fail, requestEmailVerification: fail, verifyEmail: fail,
      }) },
      { provide: SessionService, useValue: Object.freeze({}) },
    ],
  })(LimitModule);
  const app = await NestFactory.create(LimitModule, new ExpressAdapter(), {
    logger: false, abortOnError: false,
  });
  app.useGlobalFilters(new ProblemFilter());
  const context = new RequestContextMiddleware();
  let blocked = false;
  let codeRequested = false;
  app.use((req, res, next) => {
    if (ready && codeVerify) {
      // Count arrivals before the first response finishes, including concurrent submits.
      if (codeRequested) return fail();
      codeRequested = true;
    }
    const warming = req.headers["x-m003-warmup"] === warmupKey;
    if (req.socket.remoteAddress !== host || req.method !== "POST" ||
        req.url !== path || warming === ready) {
      req.socket.destroy();
      return;
    }
    if (ready) {
      if (resend && blocked) return fail();
      res.once("finish", () => {
        const retry = Number(res.getHeader("Retry-After"));
        if (res.statusCode !== 429 || !Number.isInteger(retry) || retry < 1 || retry > 60)
          return fail();
        console.log(JSON.stringify({ status: res.statusCode, retryAfterSeconds: retry }));
        if (!blocked) {
          blocked = true;
          // Observe through expiry, including the final M007 edit back to six digits.
          clearTimeout(expiry);
          const observe = codeVerify ? 15 : resend ? 5 : -1;
          expiry = setTimeout(() => process.exit(0), (retry + observe) * 1000);
        }
      });
    }
    context.use(req, res, next);
  });

  await app.listen(0, host);
  const { address, port } = app.getHttpServer().address();
  if (address !== host || port === 4000) return fail();
  // Leave the first over-limit request to Android. Stop before the first hit expires.
  expiry = setTimeout(() => process.exit(ready ? 0 : 1), 59_000);
  let reset;
  for (let count = 1; count <= limit; count++) {
    reset = await warmup(port, limit - count);
  }
  ready = true;
  console.log(JSON.stringify({ port, limit, remaining: 0, resetSeconds: reset }));
}

main().catch(fail);
