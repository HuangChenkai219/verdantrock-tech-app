# M1.3.1 controlled transport implementation plan

Authorized scope: offline code and isolated tests only. No external requests, formal grants, production writes or migrations.

1. Use existing UsageLedger/provider_runs/provider_usage in ONE canonical database. Add an optional transactional reservation recorder, preserving existing callers. Store immutable approval, exact authority path, byte holds, pending requests and audit state in existing provider_runs JSON. No new budget DB/schema.
2. Fixed HTTPS allowlist; one requests HTTPAdapter with retries=0, redirects disabled and TLS required. Reserve attempt and maximum body credit before sending; stream uncompressed HTTP entity bytes within credit. Unknown attempts remain charged and require reconciliation. Never retry.
3. Feed PyArrow ParquetFile ONLY a Python random-access object whose range reads use the controlled HTTP gate. Disable native S3, remote URI readers, prebuffering and threads. Pin assets/ETags, inspect metadata allocation estimates before bounded row-group decode, request the existing nine columns, then reuse adapt_overture/classifier and isolated sample ingress.
4. Preflight is offline; future Prepare needs explicit new approval and canonical audit-write permission, makes safe backups, never resets campaign identity. Discovery (STAC/docs/listing) and data execution share one 24-attempt batch. Pause for actual-version/asset/rights review; resume only from this documented checkpoint, never re-send uncertain calls.
5. Mock HTTP/real local Parquet plus isolated existing schemas test quotas, bytes, ranges, ETags, licences, request uncertainty, replay, source drift and M1/M3 compatibility. Fresh final regression and hash/integrity checks; deliver five reports and stop.

HTTP entity-body bytes are distinguishable from TCP/TLS/header bytes. Do not claim OS-level traffic metering or protection against an untrusted server flooding a kernel buffer. If literal wire-octet policing is required, live execution remains blocked pending a separately approved enforcement mechanism.
