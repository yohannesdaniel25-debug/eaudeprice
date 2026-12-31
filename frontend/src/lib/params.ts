type Param = string | string[] | undefined;

/** A URL can repeat a parameter (?q=a&q=b). Only the first one counts. */
export function first(value: Param): string | undefined {
  return (Array.isArray(value) ? value[0] : value) || undefined;
}

/** Anything that is not a sensible page number becomes page 1. */
export function pageNumber(value: Param): number {
  return Math.min(Math.max(1, Number.parseInt(first(value) ?? "1", 10) || 1), 1000);
}
