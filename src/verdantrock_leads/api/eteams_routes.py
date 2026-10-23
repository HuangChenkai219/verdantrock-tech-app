"""Read-only E-teams mapping preparation. No connection or delivery exists.

CRM admission remains owned by LeadCollectionService. A CRM permission never
becomes an external-destination grant; no values are prepared for transmission.
"""
from typing import Literal
from uuid import UUID
from fastapi import Depends, Request
from pydantic import Field, field_validator

from .auth import ApiError
from .contracts import Envelope
from ..b2b_sources.models import SafeModel


class EteamsPreview(SafeModel):
    lead_id: UUID
    mapping_version: Literal['eteams.draft.v1']
    mapping: dict[Literal['name','country_code'], Literal['customer_name','country_code']] = Field(min_length=1,max_length=2)

    @field_validator('mapping')
    @classmethod
    def fixed_mapping(cls,value):
        expected={'name':'customer_name','country_code':'country_code'}
        if any(expected[key]!=target for key,target in value.items()):raise ValueError('mapping_not_supported')
        return value


def install(app,*,require,ok):
    current=Depends(require('read'))

    @app.post('/v1/experience/eteams-preview',response_model=Envelope[dict])
    def preview(body:EteamsPreview,request:Request,principal=current):
        # Same independent sales-export role boundary as ManagementService's
        # existing sales export. A researcher review permission is insufficient.
        if principal.role not in {'admin','sales'}:raise ApiError('forbidden',403)
        projection=app.state.leads.crm_projection(str(body.lead_id),purpose='crm')
        if projection['country_code'] not in principal.countries:raise ApiError('scope_forbidden',403)
        eligible=projection['eligible'] is True
        allowed=set(projection.get('provenance',{}).get('allowed_fields',[])) & {'name','country_code'} if eligible else set()
        available=allowed & set(projection.get('prefills',{}))
        source_reason=projection.get('blocked_reason') if projection.get('blocked_reason') in {
            'rights_denied','sales_not_eligible','source_not_supported'} else None if eligible else 'source_unavailable'
        reasons=['eteams_connection_unconfigured','target_schema_unverified','destination_rights_unverified']
        if source_reason:reasons.append(source_reason)
        mapping=[dict(source_field=source,target_field=target,source_available=source in available,
            target_verified=False) for source,target in sorted(body.mapping.items())]
        return ok(request,dict(lead_id=str(body.lead_id),mapping_version=body.mapping_version,mapping=mapping,
            required_permission='export_sales',source_eligible=eligible,source_blocked_reason=source_reason,
            blocked=True,blocked_reasons=reasons,connection_state='unconfigured',target_schema_status='unverified',
            payload_preview=None,request_saved=False,transmitted=False,operation_receipt=None,network_requests=0))
