import test from "node:test";
import assert from "node:assert/strict";
import { isolatedRedisUrl } from "./isolated-redis.mjs";
test("reset uses separate Redis databases and rejects overrides of the selected index", () => {
  assert.equal(
    isolatedRedisUrl("integration", {}),
    "redis://127.0.0.1:56379/14",
  );
  assert.equal(isolatedRedisUrl("e2e", {}), "redis://127.0.0.1:56379/15");
  for (const path of ["", "0", "14", "15?db=0", "15/", "15#2"])
    assert.throws(
      () =>
        isolatedRedisUrl("e2e", {
          TEST_E2E_REDIS_URL: "redis://localhost/" + path,
        }),
      /REFUSING/,
    );
  assert.throws(() => isolatedRedisUrl("staging"));
});
