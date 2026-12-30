// Loaded only by the isolated Playwright API. Keep the provider, cache,
// recommendations and PostgreSQL real. Replay only the external HTTP replies.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SafeOutboundHttpClient } from "../../apps/api/dist/common/safe-outbound-http.client.js";

assert.equal(process.env.NODE_ENV, "test");
assert.equal(process.env.DATABASE_PURPOSE, "e2e");
assert.notEqual(process.env.SARBATO_GEOAPIFY_LIVE_TEST, "true");
process.env.ACCOMMODATION_DISCOVERY_PROVIDER = "geoapify";
process.env.GEOAPIFY_API_KEY = "offline-fixture";

const places = JSON.parse(
  readFileSync(
    new URL(
      "../../apps/api/test/fixtures/geoapify-reviewed-properties.json",
      import.meta.url,
    ),
    "utf8",
  ),
);
const original = SafeOutboundHttpClient.prototype.fetch;
SafeOutboundHttpClient.prototype.fetch = async function (url, init, options) {
  if (new URL(url).hostname !== "api.geoapify.com")
    return original.call(this, url, init, options);
  assert.equal(url.origin, "https://api.geoapify.com");
  assert.equal(init.headers["x-api-key"], "offline-fixture");
  const collection = (features) =>
    Response.json({ type: "FeatureCollection", features });
  if (url.pathname === "/v1/geocode/search") {
    assert.ok(url.searchParams.get("text"));
    return collection([
      {
        type: "Feature",
        properties: {
          formatted: "Piața Universității, București, România",
          lat: 44.4355,
          lon: 26.1025,
        },
      },
    ]);
  }
  assert.equal(url.pathname, "/v2/places");
  assert.match(url.searchParams.get("filter"), /^circle:26\.1025,44\.4355,/);
  return collection(places);
};
