import { z } from "zod/v3";

export const retentionRunSchema = z.object({
  policyId: z.string().uuid(),
  mode: z.enum(["DRY_RUN", "EXECUTE"]),
  limit: z.number().int().min(1).max(1000).default(250),
  confirmation: z.literal("EXECUTE_RETENTION").optional(),
  reason: z.string().trim().min(8).max(2000),
});

export const deletionExecutionSchema = z.object({
  confirmation: z.literal("EXECUTE_DELETION"),
  reason: z.string().trim().min(8).max(2000),
});

export const backupScheduleSchema = z.object({
  cronExpression: z.string().trim().min(5).max(80),
  timezone: z.string().trim().min(3).max(80),
  retentionDays: z.number().int().min(2).max(3650),
  minimumVerified: z.number().int().min(2).max(100),
  reason: z.string().trim().min(8).max(2000),
  version: z.number().int().positive(),
});
