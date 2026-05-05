import type { SourceRead } from "../types/generated";
import { resolveNextSort, sortSourcesStable } from "./sourcesSorting";

const assert = (condition: boolean, message: string) => {
  if (!condition) throw new Error(message);
};

const buildSource = (overrides: Partial<SourceRead>): SourceRead => ({
  id: overrides.id ?? 1,
  name: overrides.name ?? "Source",
  kind: overrides.kind ?? "WEBSITE",
  seed_url: overrides.seed_url ?? "https://example.com",
  sitemap_url: overrides.sitemap_url ?? null,
  language: overrides.language ?? null,
  category: overrides.category ?? null,
  priority: overrides.priority ?? 0,
  is_active: overrides.is_active ?? true,
  created_at: overrides.created_at ?? "2026-01-01T00:00:00Z",
  updated_at: overrides.updated_at ?? "2026-01-01T00:00:00Z",
  crawl_policy: overrides.crawl_policy ?? null,
});

export function runSourcesSortingTests(): void {
  const toggled = resolveNextSort("name", "asc", "name");
  assert(toggled.direction === "desc", "same-column click should toggle asc -> desc");

  const switched = resolveNextSort("name", "asc", "priority");
  assert(switched.direction === "desc", "new priority column should use default desc");

  const a = buildSource({ id: 1, priority: 10, name: "A" });
  const b = buildSource({ id: 2, priority: 10, name: "B" });
  const c = buildSource({ id: 3, priority: 5, name: "C" });
  const stable = sortSourcesStable([a, b, c], "priority", "desc").map((x) => x.id);
  assert(stable.join(",") === "1,2,3", "equal priority rows should keep original order");

  const alpha = buildSource({ id: 10, name: "Alpha", priority: 1 });
  const beta = buildSource({ id: 11, name: "Beta", priority: 3 });
  const gamma = buildSource({ id: 12, name: "Gamma", priority: 2 });
  const descByPriority = sortSourcesStable([alpha, beta, gamma], "priority", "desc").map((x) => x.id);
  assert(descByPriority.join(",") === "11,12,10", "priority desc ordering should match expected");
}
