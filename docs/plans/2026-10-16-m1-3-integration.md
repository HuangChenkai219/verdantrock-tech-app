# M1.3 implementation plan

Scope: offline Singapore registry/place integration under Architecture Baseline v1.0; no external HTTP, formal DB writes, migration or source activation.

1. Snapshot formal databases and historical evidence. Audit retained real records and source restrictions. Prefer Overture for a future bounded trial; actual SG coverage remains unknown.
2. Test first: reuse existing Overture SourceRecord/BusinessLocation with a read-only place bridge. Keep stable place IDs separate from legacy Company IDs; reject ambiguous provenance, unknown/mixed licences and unreviewed destinations.
3. Add a narrow server-owned map-use permission built on RightsGrant. Reuse the existing relationship journal and matcher, with provider-aware permissions. Add review export only; never sales admission.
4. Adapt M3 projection and optional source selection without changing MapPlace. Preserve OSM/Google restrictions. Test review, undo, source drift, denied fields, duplicate reads and HTTP output on isolated stores.
5. Produce a read-only audit/plan command. No execute command or execution grant in this phase. Specify the missing current-release/asset and transport-budget evidence before authorizing live Overture extraction.
6. Run focused tests then final regression. Recheck database hashes/history and produce the five requested reports with real/isolated/unknown results separated.
