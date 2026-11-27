# ACRA Public Dataset Versioning and Filtered Download Consistency Inquiry

**Draft for review. Unsent.**

Dear data.gov.sg Technical Support Team,

I am writing on behalf of VerdantRock Technology. We are developing an internal enterprise discovery and manual review workflow that uses a small, filtered projection of the Accounting and Corporate Regulatory Authority (ACRA) public register.

We are working with ACRA Information on Corporate Entities ('C'), Dataset ID `d_c0650f23e94c42e7a20921f4c5b75c24`. Our integration uses the documented public v2 Get Dataset Metadata endpoint and the public v1 Filtered Download Initiate and Poll flow. When Poll returns a ready result, the client retrieves the CSV from the returned link. We received an HTTP 200 Metadata response containing the dataset identity, `lastUpdatedAt`, and column information. We did not see a discrete dataset release identifier in that response. We would like to establish what assurance a public consumer can obtain that a filtered CSV corresponds to a specific publication.

Could you please clarify the following?

1. Can public API consumers obtain an immutable release identifier for each completed ingestion? What does the `version` in the data-owner Write APIs identify, and how, if at all, does it relate to public Metadata, the dataset history shown in the portal, and Filtered Download?
2. Is there a supported public History API, or a way to download a historical file using a unique history or release identifier? If so, how are an archived file, the ingestion timestamp, and the publication identifier associated, and how long are those files available?
3. When a consumer calls Initiate and then Poll with the same dataset and filters, does the service guarantee the same download job and publication, including if another ingestion completes in between? Is there a supported version precondition, publication checksum, strong ETag, or other verifiable file identifier? If a validator is available, what representation and lifetime does it cover?
4. What guarantees, if any, apply to the precision, uniqueness, and monotonicity of `lastUpdatedAt`, including rollback and cache behavior? Is there a documented consistency or visibility window between public Metadata and the file-generation queue?
5. Do the public Metadata, Initiate, Poll, and final file GET share the same rate limit and daily quota? How is each request type counted, including the file GET at a delegated host and attempts for which a client receives no response? What timezone and boundary define a quota day, and does the limit reset at 00:00 UTC?

Links to the applicable public documentation, OpenAPI definitions, or written consistency guarantees would help us implement the supported workflow and describe its assurances accurately. Where a capability is unavailable to public consumers, confirmation of that boundary would also be helpful.

Thank you for your time.

Kind regards,

VerdantRock Technology
