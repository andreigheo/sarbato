import { expect, it, vi } from "vitest";
import { mergeCreative } from "./studio";
const base = {
  id: null,
  workspaceId: "x",
  conceptTitle: "Titlu",
  conceptDescription: "",
  palette: [],
  boards: [{ id: "b", name: "Idei", items: [] }],
  version: 1,
  createdAt: null,
  updatedAt: null,
};
const idea = {
  id: "i",
  kind: "text" as const,
  label: "idee",
  category: "general",
  note: null,
  sourceUrl: null,
  mediaId: null,
  fileName: null,
  colorHex: null,
  position: 0,
};
it("keeps changes in Studio and simultaneous additions on a board", () => {
  const resolve = vi.fn();
  const local = {
    ...base,
    conceptTitle: "Nou",
    boards: [{ ...base.boards[0], items: [idea] }],
  };
  const remote = {
    ...base,
    version: 2,
    boards: [{ ...base.boards[0], items: [{ ...idea, id: "j" }] }],
  };
  const result = mergeCreative(base, local, remote, resolve);
  expect(result.conceptTitle).toBe("Nou");
  expect(result.boards[0].items.map((i) => i.id)).toEqual(["j", "i"]);
  expect(resolve).not.toHaveBeenCalled();
});
it("requires a decision for simultaneous edits and rejects another workspace", () => {
  const local = { ...base, conceptTitle: "Nou" };
  const remote = { ...base, conceptTitle: "Altul", version: 2 };
  expect(mergeCreative(base, local, remote, () => true).conceptTitle).toBe(
    "Nou",
  );
  expect(mergeCreative(base, local, remote, () => false).conceptTitle).toBe(
    "Altul",
  );
  expect(() =>
    mergeCreative(base, local, { ...remote, workspaceId: "other" }, () => true),
  ).toThrow();
});
