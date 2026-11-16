# Company Enrichment Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. The user explicitly requested direct implementation in the current project; preserve accumulated work and do not create commits or another checkout.

**Goal:** Add safe, evidence-backed company enrichment and a bounded Kuala Lumpur pilot.

**Architecture:** Independent typed discovery, HTTP safety, HTML extraction, identity/industry assessment, evidence storage and runner modules. Existing company IDs and separate ODbL scope remain authoritative; proposals precede conflict-aware audited updates.

**Tech Stack:** Existing Python/Pydantic/SQLAlchemy/Alembic; stdlib HTMLParser/robotparser; installed urllib3/certifi for DNS-pinned TLS.

**Spec:** User attachment `e0713d86-3df3-44f8-b13e-0cb4e6ee48d4/已粘贴的文本.txt`.

## Global Constraints

- No Google requests, no restricted Google content persistence, preserve all 38 IDs and authorization records.
- Back up before additive migrations; preserve companies, locations, reviews and OSM records.
- Explicit separate automatic-access and persistent-field-use rights; unknown rights block extraction/storage.
- HTTPS public destinations only, pinned DNS/TLS, bounded pages/bytes/time/frequency, no JS, no credentials, no recursive crawler.
- Unknown facts stay unknown; machine evidence does not set human verification dimensions.

## Review Focus

- DNS rebinding, redirects to private addresses and encoded credentials must fail closed.
- Group sites and product mentions must not confirm a specific factory or legal identity.
- Conflicting approved facts must not overwrite existing fields silently.
- Rejected/reversed updates must retain evidence/history and detect later edits.
- Unknown/Google/ODbL rights must not enter central field evidence or sales exports.

### Task 1: Evidence and migration

Files: `enrichment/models.py`, `enrichment/evidence.py`, migration `0005`, tests `test_enrichment_storage.py`.
Interface: evidence proposals -> audited accept/reject/undo -> canonical field pointers.

- [ ] Write and run failing tests for additive backup/migration, rights rejection, conflicts, stable evidence IDs, reversal and location separation.
- [ ] Implement typed proposals, evidence/website/run/update/fact tables and reuse existing review queue/verification dimensions.
- [ ] Run storage and original regression tests.

### Task 2: Safe extraction and assessments

Files: `enrichment/config.py`, `http.py`, `extractor.py`, `contacts.py`, `resolver.py`, `industry.py`, YAML; tests `test_enrichment_web.py`.
Interface: permitted website -> bounded in-memory pages -> minimal field proposals and explainable assessment.

- [ ] Write/run failing tests for robots, limits, SSRF, malicious redirects, timeouts, HTML/JSON-LD, business contacts, identity and facility assertions.
- [ ] Implement adapters for existing and manual website discovery; require rights attestations for extraction/storage.
- [ ] Run tests; never persist entire pages.

### Task 3: Runner, CLI and actual pilot

Files: `enrichment/service.py`, `cli.py`, script `pilot_enrichment_task4.py`, integration tests, README/report.
Interface: list/show/website/permit/run/pilot/evidence/conflicts/submit/decide/undo/status/export.

- [ ] Write/run failing integration tests with synthetic HTML and separate test DBs.
- [ ] Implement small explicit pilot, per-company run logs and safe exports.
- [ ] Audit real source rights and existing website; execute bounded permitted probes/extraction, preserve unknown outcomes.
- [ ] Run all tests, compare old table snapshots/Google history/OSM bytes and generate acceptance report.

## Progress

Audit: formal 5 Overture records (CDLA), website 1 (group site); OSM 1 relevant facility lacks website. Both integrity checks OK. Initial pytest temp permission errors require project-local basetemp; these are environment setup errors, not product failures.

Task 1: complete. Backup + 0005 additive migration applied to real DB; 33 legacy field pointers, no old business/review edits. Field approve/conflict/undo tests passed.

Task 2: complete. Safe HTTPS/robots/semantic extraction/identity/business/contact rules and offline tests passed. Official YTL terms do not establish commercial CRM use permission, so actual extraction remains blocked.

Task 3: complete implementation and retained-candidate pilot (229aa842-e30f-4178-9586-f1d5a4019b22); 5 formal + 1 ODbL candidate, no extra Google calls. Actual commercial information quality remains unverified; report must state this. Final read-only review findings corrected with failing regressions (website identity revocation, configured OSM DB path, revoked-rights decisions/quality); no deferred review findings.

Execution choices: user's direct current-project implementation overrides skill's additional design approval/worktree/commit gates. No commits, no clearing old work, no paid service authorization inferred. Unknown source rights fail closed.
