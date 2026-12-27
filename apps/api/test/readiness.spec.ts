import { expect, it, vi } from "vitest";
import type { Response } from "express";
import { HealthController } from "../src/health/health.controller";
import type { DatabaseService } from "../src/common/database.service";
import type { AsyncHealthService } from "../src/health/async-health.service";
import type { ApiEnvironment } from "@weddingos/config";

it.each(["healthy", "redis", "worker", "reference", "identity"])(
  "reports readiness over HTTP with %s state",
  async (state) => {
    const database = {
      isReady: async () => true,
      databaseIdentity: {
        findUnique: async () => ({
          environment: "test",
          databasePurpose: state === "identity" ? "e2e" : "integration",
        }),
      },
      $queryRaw: async () => [{ healthy: state !== "reference" }],
    };
    const asyncHealth = {
      state: async () => ({
        redis: state !== "redis",
        worker: state !== "worker",
        lastWorkerHeartbeat: null,
      }),
    };
    const response = { status: vi.fn() };
    const controller = new HealthController(
      database as unknown as DatabaseService,
      asyncHealth as unknown as AsyncHealthService,
      { DATABASE_PURPOSE: "integration", NODE_ENV: "test" } as ApiEnvironment,
    );
    const result = await controller.ready(response as unknown as Response);
    expect(result.status).toBe(state === "healthy" ? "ready" : "degraded");
    if (state === "healthy") expect(response.status).not.toHaveBeenCalled();
    else expect(response.status).toHaveBeenCalledWith(503);
    expect(controller.health().status).toBe("ok");
  },
);
