import { json, type RequestHandler } from "express";

const parseExport = json({ limit: "420kb" });

// Nest detects a top-level middleware named jsonParser even on scoped routes.
// Keep its global JSON parser (including rawBody for webhooks) enabled.
export const activityExportBodyParser: RequestHandler = (req, res, next) =>
  parseExport(req, res, next);
