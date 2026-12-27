import { describe, expect, it, vi } from "vitest";
import { collectPages } from "./collect-pages";

describe("cursor feeds", () => {
  it("keeps the original order and deduplicates overlapping pages", async () => {
    const read = vi.fn(async (cursor?: string) => ({
      items: cursor ? [{ id: "b" }, { id: "c" }] : [{ id: "a" }, { id: "b" }],
      nextCursor: cursor ? null : "b",
    }));
    expect(await collectPages(read)).toEqual([
      { id: "a" },
      { id: "b" },
      { id: "c" },
    ]);
    expect(read).toHaveBeenNthCalledWith(2, "b");
  });

  it("rejects a repeated cursor instead of silently reporting a partial feed", async () => {
    const read = vi.fn(async () => ({ items: [], nextCursor: "again" }));
    await expect(collectPages(read)).rejects.toThrow("Pagina s-a repetat");
    expect(read).toHaveBeenCalledTimes(2);
  });

  it("stops obsolete work after a workspace change", async () => {
    const controller = new AbortController();
    const read = vi.fn(async () => {
      controller.abort();
      return { items: [], nextCursor: "b" };
    });
    await expect(collectPages(read, controller.signal)).rejects.toMatchObject({
      name: "AbortError",
    });
    expect(read).toHaveBeenCalledTimes(1);
  });
});
