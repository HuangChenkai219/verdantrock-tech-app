# OSS-01.5.2.16｜Consolidated data.gov.sg and ACRA inquiry

**Ready for Owner review. Unsent.** Use one inquiry for the public dataset and delivery protocol. Technical support is `support@data.gov.sg`. ACRA’s official contact page lists a feedback and enquiry form if the platform refers the licence questions to the data owner. Channels checked on 2026-11-27. [data.gov.sg rate limit and support guide](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [ACRA contact](https://www.acra.gov.sg/help-support/contact-us/)

**Subject** ACRA Corporate Entities C data rights, retention, download quotas and release consistency

Dear data.gov.sg Support and ACRA Open Data team,

VerdantRock Technology is preparing a small, employee-only workflow for discovering company-level leads in Singapore's concrete and building materials sector. We plan to use the C shard (`d_c0650f23e94c42e7a20921f4c5b75c24`), limited to Local Company records with Live Company status and primary SSIC `23951`. We would request `uen`, `entity_name`, `entity_type_description`, `entity_status_description`, `registration_incorporation_date`, `primary_ssic_code`, `primary_ssic_description`, `secondary_ssic_code` and `secondary_ssic_description`. The records would be held in an isolated internal database and reviewed by a person. Our proposed workflow excludes contact and address data, automated enterprise-master or CRM entry, and public download or query access.

1. Are these nine fields, as published in this shard, covered by Singapore Open Data Licence 1.0 for internal commercial lead discovery, isolated storage, authorised employee display, human review and internal aggregate statistics? Do any fields carry additional personal data, third-party or field-specific conditions? In particular, does Local Company identify the registered entity type only, or does it provide any assurance about names and industry descriptions?
2. Do separate retention, deletion, geographic or encrypted backup and restore conditions apply to the filtered raw CSV, parsed observations, raw Metadata or non-content audit receipts and digests? Is dataset name, ACRA, acquisition date, source URL and current licence link sufficient attribution in the internal interface and reports?
3. For public, Developer and Production access, how are Metadata GET, Filtered Download Initiate, Poll and signed file GET counted? How does the 10-second rate table interact with the five-per-minute guidance? Are there shared counters, separate UTC-day or account quotas, remaining-quota indicators, access-tier requirements, or maximum file bytes or records applicable to a small controlled pilot?
4. Can a public consumer obtain an immutable release ID for a completed ingestion, or download a historical file by a release or history ID? If the data-owner Write API version or portal history is related, how is it tied to the acquired file and how long are historical files available?
5. Does Initiate followed by Poll with identical filters guarantee the same job and publication when new data is ingested concurrently? Are there supported strong validators or release preconditions, and what consistency, uniqueness, rollback, precision or caching guarantees apply to `lastUpdatedAt`, Metadata and the file-generation queue?

We would appreciate pointers to current written terms and any supported API or consistency documentation. Confirmation of capabilities that are unavailable to public consumers would also help us design the correct boundaries.

Regards,  
VerdantRock Technology

---

Consolidates the previously unsent [rights and quota inquiry](official-inquiry-draft.md) and [version and consistency inquiry](OSS-01.5.2.11_DATA_GOV_SG_INQUIRY_DRAFT.md). [Official Metadata documentation](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata) · [Official download documentation](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)
