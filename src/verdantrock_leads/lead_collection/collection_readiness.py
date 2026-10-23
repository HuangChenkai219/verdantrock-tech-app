"""Executable-code-informed approval proposals, never an execution authorization."""
from ..multi_source.google_places import field_mask


def readiness(country_code):
    mask,sku,estimate=field_mask('search','ids')
    common=dict(country_code=country_code,can_execute=False,new_network_authorization_required=True,
        production_write_allowed=False,external_requests_performed=0,
        stop_conditions=['approval_missing_or_expired','source_version_or_endpoint_change','rights_or_country_mismatch',
            'request_byte_or_cost_limit','ambiguous_commit','one_representative_sample_complete'])
    routes=[dict(rank=1,provider='sg_acra',country_code='SG',route='exact C primary SSIC 23951 / Filtered Download',
        endpoints=['https://api-production.data.gov.sg/v2/public/api/datasets/'],
        max_requests=6,max_bytes=2097152,max_records=20,max_cost_microusd=0,
        permitted_save_fields=['company_name'],reason='Historical REAL canonical path verified; fresh observation requires version and original rights validation.'),
        dict(rank=2,provider='osm',route='approved small SG bbox or official offline regional extract',
            endpoints=['https://maps.mail.ru/osm/tools/overpass/api/interpreter'],max_requests=1,max_bytes=2097152,max_records=20,max_cost_microusd=0,
            permitted_save_fields=[],proposed_storage='independent_odbl_only',
            reason='Existing bounded/ODbL implementation; exact SG bbox and endpoint approval, ODbL derivative/HTTP permission remain required.'),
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
