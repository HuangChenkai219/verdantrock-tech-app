# Task 5.2 implementation plan and ledger

Spec: user attachment `3837cf86-64e0-417e-898d-2149e6dad7b4/已粘贴的文本.txt`.

## Scope and decisions

Implement ACRA in the existing B2B package; documentation research only until a new explicit query authorization. Keep map source adapters and Google budgets untouched.

Ruling: execute in the existing checkout without another design approval or commits — the user explicitly requests implementation here and sets the approval gate after offline preflight; no Git mutation is authorized. Cost if wrong: changes remain reviewable and uncommitted.

Ruling: stage corporate entities without any registered address — the open licence excludes personal data and this feed does not certify non-residential addresses. Cost: geography/contact completeness stays unknown; a later independent permission review can add addresses.

Ruling: the first proposed pilot uses C only: one metadata request, primary 23951 search, secondary 23951 search, maximum 20 received rows total, three calls including metadata. Schema identifiers are resolved from official metadata labels rather than guessed. Cost: other shards and target industries remain uncovered.

## Interfaces / preflight scan

- ACRA subclass of EnterpriseDTO → existing field_allowed/RightsGrant: retain product/dataset scope; add registry attributes separately, no contacts.
- Staging → enrichment: explicit human promotion links an ACRA registration to a new Company, without a fictitious map location or map SourceRecord. Task4 accepts only approved, licensed ACRA links.
- Migration → old tests: additive 0007; two head revision assertions must advance from 0006, keeping their backup/preservation assertions.
- Read-only commands → data: no migration/claim/network implicit side effects.

## Steps

1. RED: mapping, SSIC versions, metadata-derived filters, rights and bounded HTTP tests. GREEN: config, typed models, SSIC mapping and adapter.
2. RED: migration, idempotent UEN staging, distinct UEN, authorization reuse, fail-stop, promotion and enrichment tests. GREEN: additive tables, transactional service, explicit one-shot authorization.
3. RED: read-only CLI and invalid schema/permissions tests. GREEN: CLI, aggregate quality and PowerShell guide.
4. Back up formal DB before upgrading; compare hashes of every historical row and authorization marker, inspect integrity/FKs, run all tests with workspace basetemp.
5. One fresh final review required by executing-plans skill. Fix substantive findings with RED→GREEN; produce the three requested reports and stop awaiting authorization.

## Review focus

Metadata field-key resolution; exact one-code filters (no invented OR); paging counts all requests; authorization binds immutable config/plan and cannot be replayed; no retries; personal data absent at transport projection and persistence; synthetic records cannot enter formal store; distinct UEN cannot merge; stale observations cannot overwrite reviewed facts; Task4 bridge cannot bypass rights or sales approval.

## Evidence ledger

- Official collection lists 27 alphabet/Other shards, monthly updates. C and Others IDs verified from official dataset pages; C updated 2026-09-16. No live API schema or server filter behavior checked yet.
- Official SSIC 2025 checked; 43904 includes multiple materials; 23993/23994 differ across 2020/2025. ACRA official notice says conversion effective 2026-05-09; data row descriptions still checked for mismatch.
- Started with historical uncommitted work preserved. No Task 5.2 network API authorization exists.

### Execution results

- Steps 1–3 implemented with RED→GREEN tests: typed config/DTO, official metadata-derived fields, discovery and bounded search, SSIC versions, UEN staging/review/rights, Task4 bridge, read-only CLI and quality.
- Step 4: backup baseline `data/diagnostics/task5_2_preservation_baseline.json`; Alembic 0006→0007 additive only. Post-test verification `task5_2_verification_faf659debea64045a95e25121d04a0c4.json`: all old table rows exact, old markers/config exact, OSM whole-file hash exact, both integrity ok and FK errors 0. Old counts remain 5 companies / 27 OSM / 38 Google IDs / 39 reviews / 33 evidence.
- Step 5: one fresh final reviewer completed. Important findings: location-based scope bypass, received-row accounting on failed filter, stale sales-eligibility metric. Minor findings: readmission recovery and spacing past deadline. All fixed in one RED→GREEN pass; seven new regression cases first failed then passed. No second review dispatched.
- Additional bridge verification checks Task4 existence changes actual company verification, and ACRA industry review/undo changes only the independent industry dimension.
- Final scoped tests: 53 passed in 21.26s (`task5_2_review_green.log`). Final full suite: 331 passed in 126.10s, 0 failures/errors/skips, exit 0 (`task5_2_full_final.log/.xml`). Original 278 preserved; two expected migration head assertions advanced to 0007.
- Actual CLI preflight/dry-run/quality returned success without network; unauthorized execute refused with authorization_required. New formal ACRA tables all empty and actual business API requests 0. All three requested reports and PowerShell guide delivered.
- Rulings retained: existing checkout/no Git mutations; corporate fields only/all addresses withheld; narrow C primary/secondary 23951 pilot with three total calls including metadata. These tradeoffs and unresolved live schema/filters/version checks are explicit in reports.
- Offline scope complete. Real-data acceptance pending NEW user authorization. Stop at user-defined gate; no business network request, valid authorization file, automatic crawling, global scan or subsequent phase created.

### Subsequent authorized real pilot

- Human explicitly authorized the exact C / 23951 primary and secondary / 3 total calls / 20 rows plan in this conversation. Prepared independent authorization `acra_task5_2_e16edfc463eb41a383e2a2fa1632f4c3`; preflight and 56 offline checks passed, both DBs backed up before execution.
- Actual run `94e1dd48-4178-411e-a24a-5276805eb30d`: metadata HTTP200 resolved real opaque c_* IDs and 53 columns, release2026-09-16T10:00:37+08:00; primary search HTTP409 api_http_error. Batch stopped after TWO calls; secondary not executed, no retry or other source. Root cause unknown because existing non200 transport did not read structured error details. No speculative parameter/API fix or extra request made.
- Accepted company rows/candidates/review additions 0. Source industry counts and UEN overlap unverified, not observed zero population. Registry version remains configured2025; metadata does not assert row SSIC version.
- Offline TDD fixed report ambiguity: failed search metrics now unknown rather than fabricated successful zero matches; valid empty pages still observed zero. Two cases RED→GREEN; three separate acceptance instrumentation tests keep aggregate receipts free of enterprise/private content.
- Final full suite336 passed in139.82s, exit0, 0 errors/failures/skips. Actual/Mock results separated in appended report chapters. Final history check `task5_2_live_final_verification.json`: all old rows/markers/config/authorizations preserved, OSM exact, integrityok/FK0/revisions0007 andosm0001. Only one ACRA run and two call rows added.
- Reports retain prior offline history and append latest failed-business acceptance. No request after failure; claimed authorization cannot be reused. Stop without Task5.3 or expanded search. Future diagnostic capture/official clarification and any new real call require new instruction/authorization.
