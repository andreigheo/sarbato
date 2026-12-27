import type { WorkspaceCreativeState as State } from "@weddingos/contracts";
import { useEffect } from "react";

export function mergeCreative(
  base: State,
  local: State,
  remote: State,
  resolve: (label: string) => boolean,
) {
  if (
    base.workspaceId !== remote.workspaceId ||
    local.workspaceId !== remote.workspaceId
  )
    throw Error("Workspace changed");
  const same = (a: unknown, b: unknown) =>
    JSON.stringify(a) === JSON.stringify(b);
  function pick<T>(label: string, previous: T, mine: T, theirs: T) {
    if (same(previous, mine)) return theirs;
    if (same(previous, theirs) || same(mine, theirs) || resolve(label))
      return mine;
    return theirs;
  }
  function rows<T extends { id: string }>(
    label: string,
    b: T[],
    l: T[],
    r: T[],
  ) {
    const ids = new Set([...r, ...l].map((x) => x.id));
    return Array.from(ids).flatMap((id) => {
      const get = (items: T[]) => items.find((x) => x.id === id);
      return pick(label, get(b), get(l), get(r)) ?? [];
    });
  }
  const boards = Array.from(
    new Set([...remote.boards, ...local.boards].map((b) => b.id)),
  ).flatMap((id) => {
    const board = remote.boards.find((b) => b.id === id);
    const before = base.boards.find((b) => b.id === id);
    const mine = local.boards.find((b) => b.id === id);
    if (!before || !mine || !board)
      return pick("panou", before, mine, board) ?? [];
    return {
      ...board,
      name: pick(board.name, before.name, mine.name, board.name),
      items: rows(board.name, before.items, mine.items, board.items).map(
        (item, position) => ({ ...item, position }),
      ),
    };
  });
  return {
    conceptTitle: pick(
      "titlu",
      base.conceptTitle,
      local.conceptTitle,
      remote.conceptTitle,
    ),
    conceptDescription: pick(
      "descriere",
      base.conceptDescription,
      local.conceptDescription,
      remote.conceptDescription,
    ),
    palette: rows("culoare", base.palette, local.palette, remote.palette),
    boards,
  };
}

export function useCreativeGuard(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const unload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = true;
    };
    const click = (event: MouseEvent) => {
      if (event.ctrlKey || event.metaKey || !(event.target instanceof Element))
        return;
      const link = event.target.closest("a[href]");
      if (
        link &&
        !link.hasAttribute("download") &&
        link.getAttribute("target") !== "_blank" &&
        !window.confirm("Pleci fără să salvezi modificările?")
      ) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", click, true);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", click, true);
    };
  }, [dirty]);
}
