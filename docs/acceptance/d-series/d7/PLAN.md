# D7 persistence implementation plan

Goal: approved offline Worker batches persist only into an explicitly provisioned synthetic test namespace, survive restart, and read through existing lead API/UI. Real business ingress remains separately gated.

Architecture: reuse the current workspace's leads.sqlite3 and osm_leads.sqlite3, not another database authority. Versioned `test_ingress_*` tables separate fixture records, source/version/rights, normalized entities, locations, candidates, associations, batch receipts and audits. OSM payload stays exclusively in osm_leads.sqlite3; central storage never receives its raw fields. RightsGrant is reused with test-only purpose and CRM/export denied. No historical workspace is migrated automatically.

Execution: inline with targeted red/green tests; existing dirty workspace is retained by explicit owner direction. No commits/reset/new worktree that would omit existing uncommitted dependencies. User continuous-development instruction overrides separate spec/plan approval and per-task commits.

- [x] 1. Add explicit initialization/version/path validation, transaction and receipts. Test duplicate batch and source versions, stale/invalid grants, forbidden synthetic business ingress, rollback and migration refusal.
- [x] 2. Add immutable batch/source identity and conservative entity/location matching. Only exact verified legal identifier can match entities; name/address never establishes identity. Preserve source links, observations, unknown quality and pending reviews.
- [x] 3. Bind Worker result persistence to original run and grant with a durable intent checkpoint. Target commit receipt precedes Worker completion. Pending intent without receipt requires reconciliation, never blind retry. Test committed-target/interrupted-Worker recovery.
- [x] 4. Extend existing LeadView/API and list/detail with test namespace provenance and persisted status. No new generic bridge operation or renderer DB access. OSM raw content remains blocked by existing HTTP ceiling; test Overture display rights are test-only.
- [x] 5. Create a new Windows development workspace, execute existing approval/publication UI and Worker, restart owned API/EXE and read actual persisted rows via existing desktop operations. Exercise refusal and receipts. Build independent development EXE, preserve old binaries.
- [x] 6. Review changed feature/source/control/API mappings, regenerate and check coverage. Preserve previous issue history with D7-specific evidence and remaining real-source/production gaps. One report includes data model, native evidence, protection hashes and run instructions.

Review focus: corrupt or replaced target schema, ODbL crossing partitions, same-address distinct legal entities, cross-provider legal-ID assertions without corroboration, permission expiry/revocation at read or commit, cross-store uncertain commits, and a failed Worker falsely showing ingested.

Acceptance: minimum one permitted test fixture persisted via actual Worker path, native list/detail after owned process restart; exact original batch receipt; no production or source credential changes, external requests or installation packages.

Ruling: schema2 requires explicit geometry storage permission with HTTP geometry blocked; schema1 failed workspace is preserved, not auto-migrated. Fresh isolated workspace used for native acceptance. Real-source batch ingress remains unaccepted.
