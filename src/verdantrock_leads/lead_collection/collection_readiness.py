"""Executable-code-informed approval proposals, never an execution authorization."""
from ..multi_source.google_places import field_mask


def readiness(country_code):
    mask,sku,estimate=field_mask('search','ids')
    common=dict(country_code=country_code,can_execute=False,new_network_authorization_required=True,
        production_write_allowed=False,external_requests_performed=0,
        stop_conditions=['approval_missing_or_expired','source_version_or_endpoint_change','rights_or_country_mismatch',
            'request_byte_or_cost_limit','ambiguous_commit','one_representative_sample_complete'])
    from .acra_datastore import request_plan
    plan=request_plan()
    routes=[dict(rank=1,provider='sg_acra',country_code='SG',route='ACRA C / Datastore single GET / primary23951 AND Local Company',
        endpoints=[plan['endpoint']],max_requests=plan['maximum_requests'],max_bytes=plan['maximum_response_bytes'],
        max_records=plan['maximum_records'],max_cost_microusd=0,permitted_save_fields=['company_name'],
        reason='D13 current official query documentation reviewed; actual response/schema/filter not verified. One GET proposal only, no automatic Filtered Download fallback. Sealed receiver reuses original Worker; no new source authorization.'),
        dict(rank=2,provider='osm',route='licensed small SG offline extract; asset identity not yet established',
            endpoints=[],max_requests=0,max_bytes=33554432,max_records=20,max_cost_microusd=0,
            permitted_save_fields=[],proposed_storage='independent_odbl_only',
            reason='D10 Overpass authorization consumed by timeout; no retry. PBF parser/file-evidence bridge implemented and synthetic ODbL transaction tested; real SG asset/hash/rights still required; 32MiB is parser ceiling, not available file size.'),
        dict(rank=3,provider='overture',route='hash-bound official regional Parquet sample / controlled locator',
            endpoints=['https://overturemaps-us-west-2.s3.amazonaws.com/'],max_requests=1,max_bytes=2097152,max_records=20,max_cost_microusd=0,
            permitted_save_fields=[],reason='Need exact asset/release/bbox/hash and field-to-observation binding plus approved per-record rights; legacy MY fields stale.'),
        dict(rank=4,provider='google_places',route='Text Search IDs-only one page',
            endpoints=['https://places.googleapis.com/v1/places:searchText'],field_mask=mask,sku=sku,
            max_requests=1,max_bytes=1048576,max_records=20,max_cost_microusd=0,
            permitted_save_fields=['source_record_id'],code_estimate_microusd=estimate,price_basis='local code reviewed 2026-10-09; live billing/terms not verified',
            reason='No approved key/project/quota or source content rights; retries=0, max_pages=1, no details/contacts calls; ID-only persistence ceiling.')]
    return dict(**common,ranking_basis='local code and historical evidence, not live service availability or legal approval',
        approval_validity_proposal='one owned isolated execution within an explicitly approved one-hour window',
        scope_requirement='Owner must approve exact SG region/bbox, version/asset, purpose and retention; this preview has no runnable token.',
        routes=[dict(r,can_execute=False,**({} if 'country_code' in r else {'country_code':country_code})) for r in routes])
