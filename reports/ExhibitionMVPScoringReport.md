# Exhibition MVP Findings and Scoring Report

- Workstream: EX-03 — Findings and deterministic scoring
- Date: 2026-12-01
- Repository: `ahaf138396/Jooya`
- Base: EX-02 branch `codex/ex-02-analysis-run` at `964c4f058f0aef2f39160967cc99a6a6811998de`
- Branch: `codex/ex-03-findings-scoring`
- Related issue: [#103](https://github.com/ahaf138396/Jooya/issues/103)
- Status: Scoring implementation added; review and runtime verification pending

## Scope and baseline

EX-02 provides an isolated run and stored page evidence. This change captures page language, canonical and robots metadata, H1 count, visible word count, and Persian/Arabic-script character counts. It derives deterministic findings, category scores, an overall score, and coverage from successful page evidence.

## Scoring decisions

- SEO basics has four equally counted checks per successful page: title present, title length between 10 and 60 characters, meta description present, and exactly one H1.
- Persian script is a content signal: at least 8% of extracted alphabetic characters must be in the Arabic/Persian Unicode blocks for the page to pass that signal. A page with no extracted text is unknown for this category.
- Internal-link signal passes a successful page when at least one link stays within the run's host/port scope. The report also counts inbound links among the successfully analyzed pages and flags a non-root page with no crawled inbound link when multiple pages were analyzed.
- Category scores are the percentage of passed observed checks. Overall score weights SEO 60%, Persian script 20%, and internal links 20%; unavailable category weights are renormalized over the available categories.
- Failed pages are excluded from scores and lower page coverage. They are never represented as zero-quality pages. Rule coverage reports evaluated observations against six possible observations per attempted page.
- Findings carry stable codes, severity, affected URL, evidence, and a recommended action. The score snapshot records the scoring version and criteria for downstream dashboard and PDF rendering.
- These are explainable exhibition heuristics. They do not claim search ranking or general website quality.

## Changed files

- `services/jooya_radar/radar/domain/services/scoring_service.py` — deterministic findings, link graph signals, category scores, overall score, and coverage.
- `services/jooya_radar/radar/domain/services/analysis_service.py` — capture visible text and SEO signals, then store scores/findings in the run snapshot.
- `services/jooya_radar/radar/domain/models.py` — persist extracted SEO and language fields.
- `services/jooya_radar/alembic/versions/20261201_101000_add_analysis_page_signals.py` — additive page-signal migration.
- `services/jooya_radar/radar/api/routes/analysis_runs.py` — include signals, scores, coverage, and findings in the typed API response.
- `contracts/api/v1/openapi.json` — update Analysis Run response schemas.
- `services/jooya_radar/test/test_scoring_service.py` — deterministic scoring, partial coverage, Persian signals, and internal-link graph tests.
- Existing Analysis Run and migration contract tests updated for the new stored evidence and migration head.

## Verification

From `services/jooya_radar`:

| Command | Result |
|---|---|
| `python -m pytest -q test/test_scoring_service.py test/test_analysis_service.py test/test_api_schema_contract.py test/test_migration_compatibility.py::test_migration_revisions_form_single_forward_apply_chain_with_downgrades test/test_migration_compatibility.py::test_analysis_signal_migration_adds_and_rolls_back_signal_columns` | 22 passed |
| `python -m pytest -q` | 93 passed, 3 failed |
| `alembic heads` | `20261201_101000 (head)` |
| `python -m compileall -q ...` | Passed |
| `git diff --check` | Passed |

The three full-suite failures are the same verified baseline blockers as EX-02: two tests require the absent `core/configs/structure_only.sql` fixture, and one existing robots-policy test has an assertion that disagrees with current service behavior.

## Unverified items and remaining work

- The migration has not been applied to PostgreSQL; Docker and deployment access are unavailable in this session.
- EX-02 PR #102 is still a draft, so this is a stacked branch and must not merge before its base is accepted.
- Existing full-suite failures and missing CI checks remain unresolved.
- The operator dashboard and Persian print-to-PDF view are implemented in EX-04. The PDF is produced through the browser print dialog using “Save as PDF”; this workstream does not generate PDF files on the server.
- EX-05 adds a real offline Demo Mode backed by a dated stored LIVE run. Robots-policy integration, durable job recovery, and end-to-end deployment rehearsal remain outstanding.

## Commit

Implementation: `2b310124418f6ee143e362266534b574cfdbc831`.
