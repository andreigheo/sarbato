import { test } from "node:test";
import assert from "node:assert/strict";
import { dependenciesClean, hasValidCounts } from "./dependency-policy.mjs";

const clean = { critical: 0, high: 0, moderate: 0, low: 0 };

test("only complete, clean audit reports pass", () => {
  assert.equal(dependenciesClean(clean), true);
  for (const invalid of [undefined, null, {}, { high: 0, critical: 0 }]) {
    assert.equal(dependenciesClean(invalid), false);
  }
});

for (const level of Object.keys(clean)) {
  test(`reject findings or malformed counts at ${level} severity`, () => {
    assert.equal(dependenciesClean({ ...clean, [level]: 1 }), false);
    for (const value of [-1, null, "0", 0.1, undefined]) {
      assert.equal(hasValidCounts({ ...clean, [level]: value }), false);
    }
  });
}
