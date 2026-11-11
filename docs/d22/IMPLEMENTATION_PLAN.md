# D22 execution contract

Scope: implement confirmed single_owner_governance.v1 in the existing isolated workspace. No external calls, fixture decisions, production writes, or replacement Worker/database. Preserve D20/D21 evidence and legacy decisions. Real human enrollment and each business decision are interactive user boundaries.

## Shared native/API contract

Fixed signed endpoint POST /v1/owner/control. Exact request bytes signed as HMAC-SHA256(key, b"POST\n/v1/owner/control\n" + body). Header X-Owner-Host-Signature. Body JSON has operation: status | materials | receipt | challenge | apply. No arbitrary URL/path/command. For challenge/apply: action, operation_id UUID, payload object; challenge binds fingerprint(payload), action and operation ID. Apply also supplies challenge_id, nonce, windows proof {sid_sha256, native_exe_sha256, credential_verified}. Server checks protected host binding; Renderer cannot supply proof directly.

Actions: enroll, reauth, activate_policy, migrate, source_review, seal, worker_execution, execute_worker, revoke. Native prompts existing Windows credentials for enroll/reauth, verifies returned Windows TokenUser matches current SID; other mutations require fresh Owner session and explicit native confirmation. Native owns session and signing material, never returns bearer to Renderer. Unknown results recover only through receipt(operation_id).

Host key private file in fixed workspace owner-host.json: {version:1, protected_key: base64 DPAPI encrypted JSON}. Inner {version:1,key_hex,workspace_path,sid_sha256,native_exe_sha256}; fixed DPAPI entropy VerdantRock.OwnerHost.v1. Session uses owner-session.dpapi, entropy VerdantRock.OwnerSession.v1. Backend/native load same Windows-user protected host; closed canonical workspace; no credential logging.

Session claims from enroll/reauth: {operation_id,sid_sha256,expires_at,employee_id}. Token HMAC-SHA256(key, UTF8("owner-session\n"+operation_id+"|"+sid_sha256+"|"+expires_at)).hex(). Backend persists token hash in original M3 sessions. Native strips session_claim from Renderer result, derives and protects token locally. Do not put plaintext token in command receipt.

Owner runtime exposes .control(body, signature, raw_body, bearer=None). Existing app optional owner_runtime; strict fixed route. Runtime factory loads host only when configured; locked otherwise. New real Owner employee uses original employee model/store, issuer https://local-owner.verdantrock/windows and SID hash subject. Existing fixture employees remain unchanged. Bootstrap requires trusted signed credential verification; fresh proof recorded. One Owner per workspace.

Backend business collaborator interface: inspect(actor) -> dict; migrate(actor,payload,policy) -> dict; decide(actor,action,payload,policy) -> dict; execute(actor,action,payload,policy) -> dict. This collaborator alone connects source/seal/Worker. Missing collaborator denies rather than simulated success. Runtime policy/decisions use original management objects/commands/audit and expose authenticated list/status. Policy document and current code SHA bound at activation. Decisions bind actual subject/revision, limited scope, expiry; revocation/expiry/emergency block execution. Externally required dual review remains denied. Claims are local Windows trust, never external legal identity proof.

UI native IPC api_owner accepts operation/action/operation_id/payload; native derives proof and handles challenge/apply sequentially. UI must show exact action/materials/expiry and preserve unknown operation ID for receipt recovery. It must not claim activation or business success from status HTTP alone.

## Tasks / ownership

1. Native agent: owner.rs, narrow Bridge additions, Cargo features, main IPC; targeted Rust tests. Never perform real enrollment/approval.
2. Backend agent: management/owner_runtime.py, api/owner_routes.py, app optional wiring, targeted tests; do not edit source ingestion/Worker or frontend.
3. UI agent: api/owner.ts, OwnerGovernancePanel.tsx, minimal settings/source entry, targeted frontend checks; use shared contract.
4. Root: source/Worker collaborator and closed adapters, original service integration, host preparation/lifecycle, integrity freeze, coverage, unified report and native readonly verification.

## Acceptance

RED/GREEN targeted identity/replay/expiry/RBAC/revocation/subject mismatch/rights/transaction tests; no historical full suite. Offline tests labeled synthetic. Build final Windows development EXE; verify real local API/native readiness. Actual Owner/policy/source/seal/Worker/lead readback reported separately. Preserve original pending ID 7a19d2d5-013a-4d61-9885-bc42ddd7bda4 and legacy Subject 0f0cde22daf472be7ff2fbdc3ef36700caae8b6544d40b92dc9a38b0336ced49. New source Subject references legacy hash without rewriting it. No automatic actual business decisions. Update features.json then generate/check matrices.

## Progress

- Initial: current branch codex/d18-collection-controls; D20/D21 uncommitted changes preserved.
- Ruling: Windows-local host trust is deliberately narrower than SSO; user must perform credential prompt and each decision. No automatic approvals even after policy confirmation.
