import { ExpressAdapter } from "@nestjs/platform-express";
import type { Express, Request, Response } from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";
import { activityExportBodyParser } from "../src/common/activity-export-body-parser";

describe("API JSON parsing", () => {
  const adapter = new ExpressAdapter();
  const app: Express = adapter.getInstance();
  const exportRoute = "/api/v1/workspaces/:workspaceId/activity-exports";
  app.use(exportRoute, activityExportBodyParser);
  adapter.registerParserMiddleware(undefined, true);
  app.post(
    [exportRoute, "/api/v1/auth/sessions"],
    (req: Request & { rawBody?: Buffer }, res: Response) => {
      res.json({
        length: req.body?.value?.length,
        raw: req.rawBody?.toString(),
      });
    },
  );

  it("preserves JSON and original bytes on unrelated routes", async () => {
    const raw = '{ "value": "test" }';
    const result = await request(app)
      .post("/api/v1/auth/sessions")
      .type("json")
      .send(raw)
      .expect(200);
    expect(result.body).toEqual({ length: 4, raw });
  });

  it("accepts larger payloads only on the activity export route", async () => {
    const value = "x".repeat(150_000);
    await request(app)
      .post("/api/v1/workspaces/example/activity-exports")
      .send({ value })
      .expect(200, { length: value.length });
    await request(app)
      .post("/api/v1/auth/sessions")
      .send({ value })
      .expect(413);
  });
});
