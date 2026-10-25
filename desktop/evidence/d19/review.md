# D19 focused code review

Date: 2026-10-25. Scope: D19 CSV native Select/Confirm/Cancel, CSV bridge and frontend flow, registered real-asset admission/API, and workspace startup/cleanup changes with adjacent interfaces. The existing dirty D10-D18 changes were not treated as D19. Reviewed the D19 plan, before-source hashes, implementation report, native read-only evidence and available targeted test logs.

## Findings and resolution

- **P1 resolved in source:** duplicate Confirm IPC delivery previously consumed the selection before reserving the operation key. Its `csv_selection_invalid` response could clear the frontend receipt lock while the first request was still committing. Confirm now reserves the key before its first await, health check or token consumption. Duplicate delivery returns `control_result_query_required` with status 0, preserving the original key for receipt queries. Added tests cover frontend key retention and eight concurrent reservations with one owner.
- **P2 resolved in source:** review details previously survived an identity change or a stale detail response. The panel now clears review state on context changes and accepts detail responses only for the current context. Final inspection confirms that context includes employee, generation, role, countries and connection error; the cleanup effect depends on that context.

No remaining P0/P1 was identified within this focused review. The two reported findings are resolved at the source-review level. This reviewer did not rerun tests, build binaries, launch services/UI, select or confirm a file, upload data, seal records, or submit Worker work. Test execution and final executable verification remain evidenced by the coordinating task's logs, not by this review.

## Acceptance limits

Native evidence reviewed covers read-only access and restart, not real CSV receipt or business acceptance. The manual observation recorded no new real receipt, no scripted selection/confirmation, no seal and no Worker submission. Registered asset matching does not establish independent source approval. Existing synthetic records remain synthetic; real seal/Worker/business readback require their separate approvals and evidence. Release remains Deferred / Pending Owner Approval.
