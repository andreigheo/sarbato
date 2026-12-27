import { expect, it, vi } from "vitest";
import { z } from "zod/v3";

// The compatibility entry point still traverses invalid collections without
// the local patch. Keep this check until the contracts use native Zod 4.
it("rejects oversized collections before visiting their elements", async () => {
  const visit = vi.fn((value: string) => value);
  const item = z.string().transform(visit);
  expect(z.array(item).max(1).safeParse(["a", "b"]).success).toBe(false);
  expect(
    (await z.array(item).length(1).safeParseAsync(["a", "b"])).success,
  ).toBe(false);
  expect(
    z
      .set(item)
      .max(1)
      .safeParse(new Set(["a", "b"])).success,
  ).toBe(false);
  expect(visit).not.toHaveBeenCalled();
  expect(z.array(item).max(1).parse(["a"])).toEqual(["a"]);
});
