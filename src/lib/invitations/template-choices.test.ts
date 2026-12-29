import { describe, expect, it } from "vitest";
import { invitationTemplates } from "./editor-model";
import { chosenTemplates, readChoices, toggleChoice } from "./template-choices";

describe("invitation shortlist", () => {
  it("round-trips the full catalog, storing only model ids", () => {
    const ids = invitationTemplates.map((t) => t.id);
    expect(ids).toHaveLength(500);
    expect(chosenTemplates(readChoices(JSON.stringify(ids)))).toEqual(
      invitationTemplates,
    );
  });
  it("ignores corrupt, repeated or obsolete items and keeps selection order", () => {
    for (const raw of [null, "{", "{}", "false", '"classic"'])
      expect(readChoices(raw)).toEqual([]);
    const raw = JSON.stringify([
      "luna",
      null,
      "missing",
      "constructor",
      "luna",
      {},
      13,
      "classic",
      "garden",
    ]);
    expect(readChoices(raw, 2)).toEqual(["luna", "classic"]);
    expect(readChoices(raw)).toEqual(["luna", "classic", "garden"]);
  });
  it("can remove a favorite without changing an independent comparison", () => {
    const pair = readChoices('["minimal","luna"]');
    const saved = toggleChoice(pair, "minimal");
    expect(saved).toEqual(["luna"]);
    expect(toggleChoice(saved, "classic")).toEqual(["luna", "classic"]);
    expect(pair).toEqual(["minimal", "luna"]);
  });
});
