# D12 ACRA reception implementation plan

Goal/spec: implement the owner's D12 controlled ACRA new-observation bridge, preserving OfflineAcraTransport, original M1 tables, approval/RBAC/rights and unknown-receipt protections. No external requests, production writes, old-data relabelling, automatic commits or release work.

Architecture: bounded host-only reception validates captured bytes and an independently reviewed hash-bound policy, then seals permitted DTOs in immutable records using existing management transactions/audit/idempotency. A closed received-observation adapter feeds the existing BusinessIngress/commit_batch and publication system. Synthetic acceptance uses a fresh empty canonical-schema test workspace, never the formal or historical stores. No Renderer file/URL upload or live transport factory.

- [x] Task 1 RED/GREEN: `acra_reception.py` bounded metadata/version/schema/CSV/hash/receipt policy validation; immutable management seal, same-key recovery, replay identity, field/grant expiry guards. Test synthetic/real boundaries and malformed/truncated/duplicate input. No grant issuance.
- [x] Task 2 RED/GREEN: fixed `received_acra_provider.py`; minimally extend existing Provider DTO, BusinessIngress, publication, result/provenance projections. Test original approval gates, atomic rollback, duplicate/new-version conflict, unknown commit locks and original receipt recovery. Retained D8 path remains unchanged.
- [x] Task 3: fixed read-only API/native enum and original source page; show preparation/seal provenance/version/test scope/permission/run/commit counts/errors. Reuse Worker and lead list/detail controls. Disabled external execution. Compile/type/security checks.
- [x] Task 4: new isolated workspace and one real Windows EXE/API/Worker acceptance, restart reads, integrity, independent final security review, explicit coverage mapping and render/drift gate. Unified report and bridge explanation, original proposal reviewed (bounds preserved, false stays false), unique issue ledger updated.

Interface: Task1 produces `AcraReception(management, capture_id, config_dir)` with root/snapshot_id/observation_id, verify/batch/summary, synthetic origin. Task2 consumes it with no network and existing approval authority. Task3 only exposes a fixed read status; no host seal/selection/grant API. Task4 uses existing native control and original operation keys, not fixture API-success mocks.

Review focus: forged real/source flags; partial/changed CSV/version/schema; receipts vs target atomic commit; expired/revoked current field rights; synthetic rows mislabelled as real or sales eligible. All remain fail-closed. Current official GET-body protocol cannot be verified without owner-approved external access: not a technical-ready assertion.

Use superpowers:executing-plans inline and test-driven-development; one final independent reviewer. User's continuous-development/no-commit instructions override intermediate approval and automatic commit boilerplate. Preserve all current dirty D10/D11 work. Evidence replaces extra per-task reports.

Final review: two Important authority findings fixed with RED/GREEN predicates (exact six total/daily cap; current expiry before commit). Industry scope hardened; raw credential/poll delegation checked independently with local spies. No re-review or commit. Unknown current protocol/real capture composition and old source-bound workspace migration remain explicitly unresolved; original proposal stays false. Current original-key receipt queries do not replay commands.
