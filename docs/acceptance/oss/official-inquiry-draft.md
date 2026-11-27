# OSS-01.5.2.15｜Official inquiry draft

**Status** Draft only. No message or request sent. Suggested recipient is the data.gov.sg support address published in the [API Rate Limits guide](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits). ACRA's published enquiry channel can also be consulted for field-specific questions. [ACRA Open Data Initiative](https://www.acra.gov.sg/resources/open-data-initiative/)

**Subject** ACRA Corporate Entities C dataset licensing, retention and API quota questions

Dear data.gov.sg Support and ACRA Open Data team,

We are developing an internal, single-company application at VerdantRock Technology. Only our employees would access the application. We intend to use ACRA registration information to discover business leads among Singapore concrete and building materials companies. Our proposed scope is the C shard (`d_c0650f23e94c42e7a20921f4c5b75c24`), limited to Local Company records with Live Company status and primary SSIC `23951`. We would request only `uen`, `entity_name`, `entity_type_description`, `entity_status_description`, `registration_incorporation_date`, `primary_ssic_code`, `primary_ssic_description`, `secondary_ssic_code` and `secondary_ssic_description`. No addresses or contact information would be requested.

The records would be held in an isolated internal candidate database and reviewed by a person before any further decision. We would not automatically add candidates to our enterprise master records or CRM. The software would not provide public data downloads or query access.

Could you please help us confirm the following?

1. Are the nine fields, as published in this shard, covered by Singapore Open Data Licence v1.0, subject to its standard exceptions? Are any of these fields subject to additional conditions?
2. Is the proposed internal commercial business-lead discovery an allowed use?
3. May we store the licensed fields in an isolated company database and display them to authorised employees?
4. May authorised employees review candidate evidence, record review decisions, and produce internal aggregate statistics derived from the data?
5. Can any of these fields, especially entity name or the activity descriptions, contain data relating to identifiable individuals or third-party content the Agency cannot license? Does the Local Company filter remove only entity-type risks, or is any stronger assurance available?
6. Are there different retention requirements for an encrypted copy of the original filtered CSV, its parsed fields, and non-content evidence such as digests and request receipts?
7. Is there a prescribed deletion deadline or specific backup-expiry, restore, or purge requirement? Are there geographic restrictions that apply to an internal deployment or its encrypted backups?
8. Does employee access within the same company require any additional licence or agreement? Is the dataset name, ACRA attribution, acquisition date, source link, and current licence link sufficient for the internal UI and reports?
9. For public access, Developer keys, and Production keys, which limits apply to Metadata GET, Filtered Download Initiate, Poll, and the final signed file GET? How does the per-10-second table interact with the five-per-minute guidance on Download Dataset, and which requests share a counter?
10. Are there separate UTC-day or account-wide limits? If so, what counter key, reset time, remaining-quota indication, and file-byte or row limits apply to a filtered download?
11. Is a Production API key required for the proposed recurring internal operational use, or only for higher limits and support? Would a Developer key cover a small, controlled non-production pilot?

We would appreciate links to the current terms or technical documentation for any applicable conditions. Thank you for your help.

Regards,  
VerdantRock Technology
