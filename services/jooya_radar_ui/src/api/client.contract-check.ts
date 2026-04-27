import type { operations } from "../types/generated";
import {
  forceRecrawl,
  healthz,
  readyz,
  refreshSeeds,
  refreshSitemap,
  rescheduleSeeds,
} from "./client";

type AwaitedReturn<T> = T extends (...args: never[]) => Promise<infer R> ? R : never;
type Equal<A, B> =
  (<T>() => T extends A ? 1 : 2) extends
  (<T>() => T extends B ? 1 : 2)
    ? true
    : false;
type Assert<T extends true> = T;
type Json200<T> = T extends { responses: { 200: { content: { "application/json": infer R } } } } ? R : never;

type RescheduleSchema = Json200<operations["reschedule_seeds_api_radar_v1_sources__source_id__reschedule_seeds_post"]>;
type ForceRecrawlSchema = Json200<operations["force_recrawl_api_radar_v1_scheduler_source__source_id__force_recrawl_post"]>;
type RefreshSitemapSchema = Json200<operations["refresh_sitemap_api_radar_v1_discovery__source_id__sitemap_refresh_post"]>;
type RefreshSeedsSchema = Json200<operations["refresh_seeds_api_radar_v1_discovery__source_id__seed_refresh_post"]>;
type HealthzSchema = Json200<operations["healthz_api_radar_v1_healthz_get"]>;
type ReadyzSchema = Json200<operations["readyz_api_radar_v1_readyz_get"]>;

type _RescheduleMatchesSchema = Assert<Equal<AwaitedReturn<typeof rescheduleSeeds>, RescheduleSchema>>;
type _ForceRecrawlMatchesSchema = Assert<Equal<AwaitedReturn<typeof forceRecrawl>, ForceRecrawlSchema>>;
type _RefreshSitemapMatchesSchema = Assert<Equal<AwaitedReturn<typeof refreshSitemap>, RefreshSitemapSchema>>;
type _RefreshSeedsMatchesSchema = Assert<Equal<AwaitedReturn<typeof refreshSeeds>, RefreshSeedsSchema>>;
type _HealthzMatchesSchema = Assert<Equal<AwaitedReturn<typeof healthz>, HealthzSchema>>;
type _ReadyzMatchesSchema = Assert<Equal<AwaitedReturn<typeof readyz>, ReadyzSchema>>;
