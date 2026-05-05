import type { SourceRead } from "../types/generated";

export type SortKey = "name" | "kind" | "priority" | "created_at" | "updated_at";
export type SortDirection = "asc" | "desc";

export const defaultSortDirections: Record<SortKey, SortDirection> = {
  name: "asc",
  kind: "asc",
  priority: "desc",
  created_at: "desc",
  updated_at: "desc",
};

export function resolveNextSort(
  currentKey: SortKey,
  currentDirection: SortDirection,
  clickedKey: SortKey,
): { key: SortKey; direction: SortDirection } {
  if (clickedKey === currentKey) {
    return { key: clickedKey, direction: currentDirection === "asc" ? "desc" : "asc" };
  }
  return { key: clickedKey, direction: defaultSortDirections[clickedKey] };
}

export function sortSourcesStable(
  sources: SourceRead[],
  sortKey: SortKey,
  sortDirection: SortDirection,
): SourceRead[] {
  const direction = sortDirection === "asc" ? 1 : -1;

  return sources
    .map((source, index) => ({ source, index }))
    .sort((a, b) => {
      let diff = 0;
      if (sortKey === "priority") {
        diff = (a.source.priority ?? 0) - (b.source.priority ?? 0);
      } else if (sortKey === "name" || sortKey === "kind") {
        diff = a.source[sortKey].localeCompare(b.source[sortKey]);
      } else {
        diff = new Date(a.source[sortKey]).getTime() - new Date(b.source[sortKey]).getTime();
      }

      if (diff !== 0) {
        return direction * diff;
      }

      return a.index - b.index;
    })
    .map(({ source }) => source);
}
