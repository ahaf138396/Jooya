# Web Discovery Architecture Report

- **JobName:** WebDiscoveryArchitecture
- **Date:** 2026-08-18
- **Time:** 06:40:42 UTC
- **Scope:** Source/Domain/Discovery separation, scheduler starvation, domain lifecycle and crawl budget design for Jooya.
- **Status:** Architecture and technical redesign report; no runtime behavior changed in this patch.

## 1. Executive summary

Jooya is no longer only a three-seed crawler. It is moving toward a web discovery system where seed pages discover external domains, those domains may become independently crawlable streams, and page-level intelligence should feed future scheduling and promotion decisions.

The current problem is not a single broken component. The confirmed systemic issue is that several concepts are still coupled too tightly:

```text
Seed
Domain
Source
Discovery
Ownership
Crawl Scheduling
Page Quality
Indexability
Link Graph
```

This report recommends a phased redesign that preserves existing strengths while separating the core concepts that now need independent lifecycles:

```text
Source ≠ Domain
Domain ≠ Seed
Seed ≠ Discovery
Discovery ≠ Ownership
Page Quality ≠ Page Score
Page Quality ≠ Feed Utility
URL Priority ≠ Source Fairness
```

## 2. Findings from the current codebase

### 2.1 Scheduler selection is URL-pool based, not fair-stream based

The crawler frontier dequeue query selects one globally eligible scheduled URL ordered by priority and id:

```sql
WHERE status=$1 AND (scheduled_for IS NULL OR scheduled_for <= NOW())
ORDER BY priority DESC, id ASC
FOR UPDATE SKIP LOCKED
LIMIT 1
```

This is operationally simple, but it means a source/domain with many ready URLs can dominate worker selection. Fairness between source streams or domain streams is not represented as a first-class scheduling step.

### 2.2 `source_id` is reused as both crawl context and discovery attribution

When URLs are enqueued, `urls_frontier.source_id` is written, and `frontier_url_sources` records the source that discovered the frontier URL. This preserves a useful discovery trace, but it does not distinguish:

- the seed/campaign responsible for discovery,
- the domain that owns the URL,
- the page that emitted the link,
- the source context under which the URL entered the crawl.

This is the core attribution risk. For example, if Wikipedia discovers `mehrnews.com/article/123`, the URL should not become owned by Wikipedia. It should retain Wikipedia as a discovery context while `mehrnews.com` becomes the owner domain.

### 2.3 Domain signals exist, but Domain is not yet the central lifecycle entity

The crawler already records `page_domain` beside `source_id` in `page_metadata`, and domain-specific policy objects also exist. This means Jooya has enough raw signal to backfill and evolve the model. The missing piece is a first-class Domain lifecycle that is independent of Source.

### 2.4 Link graph storage is a strength and should be preserved

`outbound_links` stores source page, target URL, anchor text, internal/external classification, and discovery timestamp. This is sufficient to preserve page-to-page graph relationships and later derive domain-to-domain graph relationships.

Therefore, the link graph is not lost even if current source attribution is imperfect. The correct move is to add ownership/discovery semantics around it, not replace it.

### 2.5 Page Decision Engine is intentionally multi-stage

The decision engine calculates content score, then applies hard-low gates, spam gates, extraction confidence gates, language gates, and feed/list handling. This explains why a lower numeric score can sometimes produce a better final quality class than a higher score: final quality is not a raw score threshold.

This design should remain intact. Future domain promotion and crawl budget logic should consume the detailed diagnostics, not flatten them into only `mean(content_score)`.

## 3. Confirmed problems

## 3.1 Source starvation

Observed behavior: when Digiato had many frontier URLs, it consumed most scheduling opportunities. After disabling Digiato, Zoomit showed the same behavior. Wikipedia did not receive enough worker attention.

Root cause category: scheduler fairness, not rate limiting.

Current selection asks:

```text
Which URL is eligible now?
```

The redesigned scheduler must also ask:

```text
Which source/domain stream has not been served recently?
```

## 3.2 Discovery and ownership are mixed

The existing model can say that a URL was discovered through a source, but it does not cleanly represent the owner domain and discovery chain as independent entities.

Correct attribution should support at least:

```text
domain_id
seed_source_id
discovered_by_page_id
discovered_by_domain_id
discovered_by_source_id
```

Example:

```text
URL: https://mehrnews.com/article/123
owner domain: mehrnews.com
seed source: Wikipedia
discovered by page: wikipedia.org/...
discovered by domain: wikipedia.org
discovered by source: Wikipedia
```

## 3.3 Domain lifecycle is missing

External domains should not immediately become Sources. They should first become Domain records with a lifecycle:

```text
DISCOVERED
  ↓
QUALIFYING
  ↓
PROMOTED / RESTRICTED / REJECTED
```

This prevents unlimited external-link expansion and gives Jooya a place to run robots, sitemap, feed, sampling, quality profiling, and promotion decisions.

## 3.4 Domain budget is missing

In the future model, crawl budget should attach primarily to Domain, not only Source. A seed source can discover many external domains; those domains must not inherit the same budget as the seed source.

Recommended first-pass budget classes:

```text
Seed Source Domain       -> baseline budget
Promoted Domain          -> quality-derived budget
Unknown Domain           -> sample-only budget
Low-quality Domain       -> reduced or paused budget
High-value Domain        -> increased budget
```

## 4. Proposed target model

```text
                         ┌─────────────┐
                         │   Source    │
                         │ Seed/Camp.  │
                         └──────┬──────┘
                                │
                         starts/discovers
                                │
                                ▼
                         ┌─────────────┐
                         │   Domain    │
                         │ owner/host  │
                         └──────┬──────┘
                                │
                              owns
                                │
                                ▼
                         ┌─────────────┐
                         │    Page     │
                         │    URL      │
                         └──────┬──────┘
                                │
                              emits
                                │
                                ▼
                         ┌─────────────┐
                         │ OutboundLink│
                         └──────┬──────┘
                                │
                             points to
                                │
                                ▼
                         ┌─────────────┐
                         │ New Domain  │
                         └─────────────┘
```

Supporting entities:

- **Source:** unit for starting or managing a crawl campaign.
- **Domain:** owner host/website for URLs.
- **Discovery:** relationship describing how a URL or Domain was found.
- **Seed:** initial crawl entry point.
- **Ownership:** URL/domain relationship to the owning website.
- **OutboundLink:** directed page-to-page edge.
- **PageDecision:** page quality/indexability/eligibility result.

## 5. Scheduler redesign

Recommended scheduler shape:

```text
Level 1: Fair Source/Domain Scheduler
                ↓
Level 2: URL Scheduler within selected stream
                ↓
Rate Limiter
```

The scheduler must pick a stream first, then a URL inside that stream. Rate limiting remains a final guardrail and should not be used to solve fairness.

### 5.1 Phase-0 fair scheduler

For the first implementation, fairness can operate between current seed/source streams:

```text
Wikipedia
Zoomit
Digiato
```

Recommended policy:

- keep per-source last-served timestamp,
- prefer streams with eligible URLs and largest starvation duration,
- preserve priority ordering inside the selected stream,
- reschedule rate-limited URLs without making that stream monopolize the next dequeue,
- expose `time_since_last_crawl_by_source`.

### 5.2 Future domain-aware scheduler

After Domain becomes first-class, fairness should operate at two levels:

1. Source/campaign fairness for seed streams.
2. Domain budget fairness for promoted and sampled domains.

## 6. External domain lifecycle

External link handling should become:

```text
External Link
  ↓
Normalize Domain
  ↓
Create/Update Domain Record
  ↓
robots.txt check
  ↓
sitemap discovery
  ↓
feed discovery
  ↓
sample URL crawl
  ↓
Domain Quality Profile
  ↓
Promote / Restrict / Reject
  ↓
Independent Crawl Stream
```

Directly converting every external domain into a Source is not recommended because external links can explode cardinality.

## 7. Domain Quality Profile

Domain quality must use distributions and gate rates, not only averages.

Recommended profile fields:

```text
sample_size
median_content_score
mean_content_score
low_quality_ratio
medium_quality_ratio
high_quality_ratio
hard_low_ratio
spam_gate_rate
language_gate_rate
mean_extraction_confidence
crawl_success_rate
duplicate_ratio
external_internal_link_profile
```

Distribution matters more than simple mean. A stable domain with scores clustered around 52 is operationally different from a volatile domain alternating between 95 and 7, even if means are similar.

## 8. Metrics required before serious crawl expansion

Add or derive:

```text
frontier_pending_by_source
frontier_pending_by_domain
frontier_eligible_by_source
frontier_eligible_by_domain
scheduler_selection_by_source
scheduler_selection_by_domain
source_starvation_duration
domain_starvation_duration
reschedule_rate_by_domain
rate_limit_reschedule_rate_by_domain
discovered_external_domains_total
external_domain_promotion_total
external_domain_rejection_total
domain_quality_distribution
time_since_last_crawl_by_source
```

These metrics should make starvation visible before it becomes a crawl-quality incident.

## 9. Migration strategy

Do not replace historical `source_id` in-place.

Recommended migration approach:

1. Preserve old `source_id` and document its current semantics.
2. Add new ownership and discovery fields/tables.
3. Backfill `domain_id` from URL host and existing `page_domain`.
4. Backfill discovery edges from `frontier_url_sources` and `outbound_links` where possible.
5. Add comparison queries to validate old attribution vs new ownership.
6. Roll out scheduler changes after stream-level metrics are available.

Existing data sources useful for backfill:

```text
page_metadata.page_domain
page_metadata.source_id
frontier_url_sources
sources
outbound_links.source_page_id
outbound_links.target_url
```

## 10. Explicit non-goals for this redesign round

Do not change these areas as part of the first Source/Domain/Scheduler redesign:

- Decision Engine internals.
- Spam Detection internals.
- Feed Processing semantics.
- Outbound Link storage semantics.
- Page Analytics split.
- Rate Limiter internals, unless scheduler changes reveal a new, measured rate-limit bug.

## 11. P0/P1/P2 implementation plan

### P0 — before serious crawl expansion

1. Separate Source / Domain / Discovery concepts.
2. Add first scheduler fairness layer to prevent Source starvation.
3. Design and validate migration/backfill for current data.

### P1 — immediately after P0

1. Implement External Link → Domain Discovery.
2. Add robots / sitemap / feed qualification for new domains.
3. Build Domain Quality Profile from Page Decision diagnostics.
4. Add Domain Promotion lifecycle.

### P2 — stabilization

1. Add scheduler fairness and budget metrics.
2. Add end-to-end tests for Source → Frontier → Crawl → Decision → Discovery → Domain → Indexer.
3. Finalize OpenSearch mapping/template before major data growth.

## 12. Final recommendation

Jooya already has valuable signals: page quality, spam diagnostics, language signals, extraction confidence, page kind, domain information, outbound links, discovery history, and crawl history. The next architectural step is to connect these signals into a coherent web discovery loop:

```text
Crawler Intelligence
        +
Page Intelligence
        +
Domain Intelligence
        +
Link Graph
        ↓
Crawl Scheduler
```

The main design risk is continuing to let Source, Domain, Seed, Discovery, and Ownership collapse into one field. The main operational risk is continuing global URL-pool scheduling without fair source/domain stream selection.

The recommended direction is evolutionary, not destructive: keep the existing link graph, decision engine, spam diagnostics, feed handling, and page metadata/analytics split, then add explicit Domain, Discovery, Lifecycle, Budget, and Fair Scheduler layers around them.
