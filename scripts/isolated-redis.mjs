export function isolatedRedisUrl(purpose, env = process.env) {
  const index = { integration: 14, e2e: 15 }[purpose];
  if (!index)
    throw new Error("Redis reset is only available for integration and e2e");
  const url = new URL(
    env[`TEST_${purpose.toUpperCase()}_REDIS_URL`] ??
      `redis://127.0.0.1:56379/${index}`,
  );
  if (
    !["redis:", "rediss:"].includes(url.protocol) ||
    url.pathname !== `/${index}` ||
    url.search ||
    url.hash
  )
    throw new Error(`REFUSING_ISOLATED_REDIS_RESET expected database ${index}`);
  return url.href;
}
