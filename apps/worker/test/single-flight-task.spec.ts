import { expect, it, vi } from "vitest";
import { singleFlightTask } from "../src/single-flight-task";
it("skips overlapping cleanup ticks and retries after a failed claim", async () => {
  const report = vi.fn();
  const error = new Error("database unavailable");
  const cleanup = vi
    .fn<() => Promise<void>>()
    .mockRejectedValueOnce(error)
    .mockResolvedValue(undefined);
  const tick = singleFlightTask(cleanup, report);
  await Promise.all([tick(), tick()]);
  expect(cleanup).toHaveBeenCalledTimes(1);
  expect(report).toHaveBeenCalledWith(error);
  await tick();
  expect(cleanup).toHaveBeenCalledTimes(2);
  expect(report).toHaveBeenCalledTimes(1);
});
