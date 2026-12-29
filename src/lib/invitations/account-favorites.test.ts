import { describe, expect, it, vi } from "vitest";
import {
  invitationFavoriteChangeSchema,
  invitationCatalogIds,
} from "@weddingos/contracts";
import { accountFavorites } from "./account-favorites";
import { invitationTemplates } from "./editor-model";

const userId = "00000000-0000-4000-8000-000000000033";

describe("account favorites", () => {
  it("validates the same catalog as the gallery and editor", () => {
    const ids = invitationTemplates.map((t) => t.id).sort();
    expect(invitationCatalogIds).toEqual(ids);
    const payload = {
      expectedUserId: userId,
      favorite: true,
      templateIds: ids,
    };
    expect(invitationFavoriteChangeSchema.safeParse(payload).success).toBe(
      true,
    );
    for (const templateIds of [[], ["unknown"], [...ids, "classic"]]) {
      expect(
        invitationFavoriteChangeSchema.safeParse({ ...payload, templateIds })
          .success,
      ).toBe(false);
    }
  });
  it("applies single-item deltas and ignores a stale refresh", async () => {
    const notify = vi.fn();
    const data = { userId, templateIds: ["luna"] };
    const delayed = Promise.withResolvers<typeof data>();
    const request = vi
      .fn()
      .mockResolvedValueOnce(data)
      .mockReturnValueOnce(delayed.promise)
      .mockResolvedValueOnce({
        ...data,
        templateIds: ["luna", "amalfi", "garden"],
      });
    const store = accountFavorites(userId, request, notify);
    await store.refresh();
    const refresh = store.refresh();
    await store.toggle("amalfi");
    expect(request).toHaveBeenLastCalledWith({
      templateIds: ["amalfi"],
      favorite: true,
    });
    delayed.resolve(data);
    await refresh;
    expect(store.snapshot().ids).toEqual(["luna", "amalfi", "garden"]);
    expect(notify).toHaveBeenCalledOnce();
  });
  it("never displays a different user's list or silently saves to local storage", async () => {
    const notify = vi.fn();
    const request = vi
      .fn()
      .mockResolvedValueOnce({ userId, templateIds: ["garden"] })
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({ userId: "other", templateIds: ["luna"] });
    const store = accountFavorites(userId, request, notify);
    await store.refresh();
    await store.toggle("garden");
    expect(store.snapshot()).toMatchObject({ ids: ["garden"], saving: false });
    expect(store.snapshot().error).toBeTruthy();
    await store.refresh();
    expect(store.snapshot()).toMatchObject({ ready: false, ids: [] });
    expect(await store.toggle("classic")).toBe(false);
    expect(notify).not.toHaveBeenCalled();
  });
});
