const levels = ["critical", "high", "moderate", "low"];

export function hasValidCounts(counts) {
  return levels.every(
    (level) => Number.isSafeInteger(counts?.[level]) && counts[level] >= 0,
  );
}

export function dependenciesClean(counts) {
  return hasValidCounts(counts) && levels.every((level) => counts[level] === 0);
}
