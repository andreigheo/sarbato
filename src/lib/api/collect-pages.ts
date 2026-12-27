/** Collect a cursor feed in server order. A refresh can move a record between pages. */
export async function collectPages<T extends { id: string }>(
  read: (cursor?: string) => Promise<{ items: T[]; nextCursor: string | null }>,
  signal?: AbortSignal,
): Promise<T[]> {
  const rows = new Map<string, T>();
  const seen = new Set<string>();
  let cursor: string | undefined;
  do {
    signal?.throwIfAborted();
    const page = await read(cursor);
    signal?.throwIfAborted();
    for (const row of page.items) rows.set(row.id, row);
    if (!page.nextCursor) break;
    cursor = page.nextCursor;
    if (seen.has(cursor))
      throw new Error("Pagina s-a repetat. Reîncarcă lista.");
    seen.add(cursor);
  } while (cursor);
  return [...rows.values()];
}
