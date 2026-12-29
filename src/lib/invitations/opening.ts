export const openingOptions = ["model", "matched", "panels", "direct"] as const;
export type Opening = (typeof openingOptions)[number];

export function readOpening(value: unknown) {
  return openingOptions.find((option) => option === value);
}

// Keep the original flags for clients that predate the opening selector.
export function chooseOpening(opening: Opening) {
  return {
    opening,
    enabled: opening !== "direct",
    style: opening === "panels" ? "split_panels" : "envelope",
  } as const;
}
