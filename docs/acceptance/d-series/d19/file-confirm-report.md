# D19 native file selection and confirmation implementation evidence

Scope: only desktop/src-tauri/src/acra_csv.rs; CSV-specific fingerprint helper in bridge.rs; desktop/src/api/acra-csv.ts; desktop/src/api/AcraCsvPanel.tsx; desktop/tests/acra-csv.test.mjs. Previous dirty work was retained. No commit, reset, source download, real upload, seal or Worker execution was performed by this implementation task.

## Interface and admission

The existing api_acra_csv command remains the only command. Closed operations are Catalog, Imports, Detail{id}, Receipt{operation_id}, Select{metadata}, Confirm{selection_id,operation_id}, Cancel{selection_id}; wire operations use snake_case. Receive no longer deserializes. Renderer paths, URLs outside the fixed metadata contract, bytes, hashes supplied as command overrides, and roles are rejected.

Select checks isolated health, native write configuration, current /v1/session admin and SG scope, current catalog can_receive_real, and registered_asset before opening the native picker. Only real_official_csv with the fixed official metadata is selectable in the normal UI:

- Dataset: d_c0650f23e94c42e7a20921f4c5b75c24
- Source: https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view
- License: https://data.gov.sg/open-data-licence
- Version: 2026-10-14
- Downloaded at: 2026-10-25T05:17:00Z (owner declaration, Singapore 13:17, minute precision)
- Exact bytes: 45802100
- Exact SHA256: f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547

The native host retains the read-only File and parent pins. Only data={state:'selected',selection_id,basename,size,sha256,metadata,employee_id,expires_at} is returned. No path or file contents are serialized. The 10-minute token binds connection fingerprint, current session JSON and current catalog JSON. At most four selections and one active picker are allowed; one janitor closes expired handles at 15-second intervals. Expired tokens cannot send, including before the janitor runs. Selection itself never reserves a dispatch key, writes pending storage or creates a backend pending record.

The page displays the selected file, digest, size, current employee, fixed source/license/version/download time and expiry. A separate checkbox and explicit confirmation button create a new operation UUID. Confirm consumes the exact token once, checks current identity/catalog/RBAC and expiry, streams a fresh digest from the same retained handle, rechecks identity/catalog/RBAC and expiry, reserves the operation ID, and only then sends. There is no second picker or reselection during Confirm. Cancel drops only a token owned by the current native connection fingerprint; it works without an API-health call and never deletes files.

Uncertain confirmation persists only the original operation UUID. Recovery queries that UUID only. No result or mismatched receipt retains the lock across renderer reload; a consumed token cannot resend. Historical UUID-only pending markers remain readable. Historical records retain their existing classification; normal UI has no synthetic or legacy origin selector. Synthetic validation tests cannot satisfy real registered-asset admission.

## Actual checks

- Red: new CsvFlow select/confirm tests failed because select was absent (5 failures).
- Red: native registration/identity helpers and token-consumption tests failed compilation because their new required helpers were absent.
- node --test desktop/tests/acra-csv.test.mjs: 8 passed.
- npm.cmd test from desktop: 115 passed, 0 failed.
- npx.cmd tsc -b from desktop: passed.
- npm.cmd run build from desktop: passed; Vite warns the main chunk is larger than 500 kB.
- cargo test --offline --manifest-path desktop/src-tauri/Cargo.toml using bundled Rust/MSVC environment: 41 passed, 0 failed.
- After strengthening the Select/Confirm/Cancel forbidden-command-field test, cargo test --offline --manifest-path desktop/src-tauri/Cargo.toml acra_csv: 7 passed, 0 failed, 34 filtered.
- Native tests emitted the existing incremental hard-link fallback warning. An initial invocation accidentally resolved Git's link.exe and failed before tests; using the project's bundled MSVC environment corrected the environment. No toolchain download was performed.

## Evidence limits and handoff

These are offline unit, state-flow, type and build checks, not a real native CSV acceptance. No real file picker was opened, no registered real CSV bytes were uploaded, and no native business receipt was obtained in this task. Source authenticity, source/rights approval, business seal, Worker submission and business readback remain independently gated. Root owns the protected-data/template before/after integrity evidence, coverage IDs/signatures, Python catalog/receive changes and final native executable build/startup validation. The normal executable was not rebuilt or started by this task; cargo test only created its test harness.

Release remains Deferred / Pending Owner Approval. Existing synthetic pending data is unchanged. A user must actively choose and confirm the registered real file before any real pending receive; no test grants real source or business approval.
