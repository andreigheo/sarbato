/** Remove a dismissed detail without losing the page filters or adding a history entry. */
export function clearSearchTarget(key: string) {
  const url = new URL(window.location.href);
  if (!url.searchParams.has(key)) return;
  url.searchParams.delete(key);
  window.history.replaceState(null, "", url.pathname + url.search + url.hash);
}
