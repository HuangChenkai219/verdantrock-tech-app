# Task 5 implementation plan

Implement inline using writing-plans, executing-plans and test-driven-development.

1. Preserve legacy YAML and classification hashes. Add a validated, editable global catalog with 14 countries, sourced geographic identities, 15 industries and language-tagged keyword review states. Stable UUIDs derive from ISO/source identities, never display aliases.
2. Add safe country/area/keyword editing, dependency checks and bounded GeoNames/geoBoundaries imports. Validate hierarchy, polygon, provenance, license and version. Missing or stale boundaries block execution.
3. Add Alembic 0006 for search rules and claimed planner executions; migrate only after SQLite backups. Keep histories append-only and make previews read-only.
4. Generate bounded provider-specific plans, deduplicate logical extractions, enforce frequencies/resources/quotas/budgets. Google always requires new authorization and cannot execute through this task's executor.
5. Add CLI and an executor for one explicit free-source task, with refreshed checks, atomic claims, polygon filtering and existing persistence isolation. Report source-scoped regional statistics.
6. Run all tests; verify Kuala Lumpur history without rescan. Verify four new geographic identities; execute one small free-source trial if reachable. Document actual coverage and unresolved boundaries.
7. Read-only final review, fix consequential findings, produce TASK5_ACCEPTANCE_REPORT.md and stop.

Decisions: The supplied task authorizes implementation in the existing workspace, so no separate checkout, commit or additional design approval is needed. Catalog extensions stay separate to preserve prior configuration semantics. City point identities do not qualify as administrative polygons. No new Google request is authorized.

Baseline: 168 tests passed in 28.34 s. Legacy databases revision 0005/osm0001; five Overture companies and 38 Google identifiers.

Execution record:

- Implemented catalog, sourced geographic metadata/imports, migration 0006, rules, provider-aware read-only planner, bounded free executor, regional statistics and CLI.
- Backed up both real databases before migration; official boundaries retain their original ODbL/Public Domain licenses. GeoNames populated places are not promoted to administrative cities. Stale Ho Chi Minh City and missing Johor Bahru municipal boundaries block execution.
- One real Singapore OSM request returned HTTP504; no data available, no retry, no Google request. Its original plan, authorization and execution marker are preserved.
- Final read-only review found disabled-rule coalescing, execution keyword scope and priority/quota allocation defects. Nine failing regressions reproduced them (including normalized selection and same-industry keyword union); corrected in one implementation pass. Planner tests: 28 passed.
- Logical history preservation and both SQLite integrity checks passed. Final regression totals and acceptance limits are recorded in TASK5_ACCEPTANCE_REPORT.md.
- No second real trial, global scan, scheduler, GUI, cloud deployment or paid-source expansion.
