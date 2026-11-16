# D10 implementation plan

Goal: finish local OSM package/Worker/ODbL transaction/query preparation, then stop at the first unapproved real data request. Existing D8/D9 engine, M3.1 approvals, source evidence and Workbuddy remain authoritative. No new external collection is authorised by the owner specification.

Execution: superpowers:executing-plans inline, necessary red/green tests and one final independent review. The owner explicitly supersedes per-task approval/commit/report ceremonies. Preserve current dirty tree; no reset, commit, push or original workspace migration.

Design: a host-bound immutable projected Overpass package with hash, source review, original RightsGrant, exact country/bbox and expiry. ProviderRecord/Batch carry the existing Candidate. Worker registry has no transport and accepts only the package. Existing intent→target transaction receipt→checkpoint sequence is reused. OSM native records/assessments remain in the existing independent ODbL database; auxiliary receipts are not a second master. Opt-in, per-record reviewed ODbL API projection never expands the global central/CSV/CRM policy. Existing relationship journal/evidence/undo remains required.

Synthetic validation uses an explicitly marked test-only target/packet, never relabelled as real ingestion; real target rejects synthetic input. Without a real approved package, business execution stays closed. No source RightsGrant or external authorization is issued during preparation.

- [x] Select a bounded subregion from the existing hash-verified SG polygon/grid; inspect current official licence and endpoint documentation (documentation only, no data API requests). Produce exact request bytes, limits, input projection, retention and stopping conditions.
- [x] Red/green package parsing, origin/hash/country/version/field checks and ODbL atomic ingress/receipt/duplicates/rollback/history. Reuse ODbL save operation in a caller-owned transaction rather than another persistence model.
- [x] Reuse Worker/publication authority and interrupted commit recovery. Query only currently licensed stored fields/coordinates from the ODbL partition; reviewed relationship projection is separately gated. No generic paths/HTTP or source grant issuing API.
- [x] Add a fixed readiness/status read and existing-page entry. Build Windows EXE and validate pending approval UI/RBAC, no fabricated data success; affected protocol regression only. External execution and real ingress evidence remain pending if no authorised sample exists.
- [x] Single implementation/acceptance report + source/licence verification report, exact minimal approval request, feature catalog/render/drift gate and unique historical issue ledger updates. Protect formal stores, prior workspaces, template/screenshots/EXEs.

Acceptance: READY_PENDING_EXTERNAL_APPROVAL is the maximum real-trial claim without new approved input. Technical tests are not real-source collection, production permission, factory proof or Sales approval. A zero-match real result is acceptable after a future approved trial; do not broaden query/retry automatically.

2026-10-23 outcome: local readiness only; external execution not authorised. Separate real-source acceptance pending. CLI compatibility retained as D10-ODBL-CLI. No commit/push or historical workspace replacement.
