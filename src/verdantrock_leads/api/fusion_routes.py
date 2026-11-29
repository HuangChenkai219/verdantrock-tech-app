"""Rights-filtered lead fusion reads through the existing desktop API."""
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, Query, Request

from ..b2b_sources.acra.collection_plan import load_catalog
from ..b2b_sources.acra.isolated_candidates import CandidateError
from ..lead_collection.contracts import LeadQuery
from ..lead_collection.errors import LeadError, safe_boundary
from ..lead_collection.fusion import FusionQuery, FusionService, LocationPrecision, MatchStatus, Mode, RegistryObservation
from ..lead_collection.fusion_scoring import load_rules
from .auth import ApiError
from .contracts import Envelope
from .preconditions import operation_preconditions
from ..lead_collection.fusion_scoring import ScoringRules


def candidate_observations(store, config_dir):
    if store is None:
        return (), False
    catalog = {row.shard:row.dataset_id for row in load_catalog(config_dir).datasets}
    result = []
    offset = 0
    for _ in range(2):
        page = store.list(shard=None,offset=offset,limit=100)
        for item in page['items']:
            try:
                detail = store.detail(item['id'])
            except CandidateError as error:
                if error.code in {'candidate_expired','candidate_not_found','acra_candidate_rights_unverified'}:
                    continue
                raise
            evidence, receipt = detail['evidence'], detail['candidate_receipt']
            fields = detail['fields']
            dataset = catalog[item['shard']]
            if (not evidence or not receipt or not receipt['committed'] or
                evidence['source_url'] != f'https://data.gov.sg/datasets/{dataset}/view'):
                continue
            result.append(RegistryObservation(case_id=item['id'],uen=fields['uen'],name=fields['entity_name'],
                industries=tuple(code for code in (fields['primary_ssic_code'],fields['secondary_ssic_code']) if code),
                observed_at=datetime.fromisoformat(item['received_at']),expires_at=datetime.fromisoformat(detail['content_expires_at']),
                revision=evidence['snapshot_id'],status=detail['status'],dataset_id=dataset,
                rights_revision=detail['revision']))
        offset = page['next_offset']
        if offset is None:
            break
    return result, offset is not None


@safe_boundary
def map_observations(leads):
    observations, partial = [],False
    if leads is None:
        return observations,partial
    for provider in ('osm','overture'):
        offset = 0
        for _ in range(2):
            page = leads.query(LeadQuery(country_code='SG',provider=provider,kind='map_place',limit=100,offset=offset),
                projection=lambda row:row if 'map_api:provenance' in row.permitted_destinations else row.model_copy(
                    update=dict(country_code='',fields={},region=None,geometry=None)))
            observations.extend(page.items)
            partial = partial or page.partial
            offset = page.next_offset
            if offset is None:
                break
        partial = partial or offset is not None
    return observations,partial


def install(app, *, require, ok, candidate_store, leads, formal=None, website_evidence=lambda _:(),
            scoring=None, allow_scoring_save=False):
    read = Depends(require('read'))
    config_dir = Path(getattr(app.state.settings,'config_dir',Path(__file__).resolve().parents[3]/'config'))

    def service(principal):
        if 'SG' not in principal.countries or principal.role == 'sales':
            raise ApiError('scope_forbidden',403)
        def registry():
            return candidate_observations(candidate_store(principal),config_dir)
        return FusionService(registry=registry,maps=lambda:map_observations(leads),
            relationships=leads.relationships if leads else lambda:(),
            rules=scoring.current_rules() if scoring else load_rules(config_dir),website=website_evidence)

    def perform(request, fn):
        try:
            return ok(request,fn())
        except CandidateError as error:
            raise ApiError(error.code,error.status) from None
        except LeadError as error:
            raise ApiError('fusion_not_found' if error.code=='not_found' else 'fusion_source_unavailable',
                           404 if error.code=='not_found' else 503) from None
        except (OSError,sqlite3.DatabaseError):
            raise ApiError('fusion_source_unavailable',503) from None

    @app.get('/v1/lead-fusion', response_model=Envelope[dict])
    def fusion_list(request:Request, principal=read, country_code:Literal['SG']='SG',mode:Mode='registry_first',
            text:Annotated[str|None,Query(max_length=200)]=None,region:Annotated[str|None,Query(max_length=100)]=None,
            industry:Annotated[str|None,Query(max_length=100)]=None,status:MatchStatus|None=None,
            min_value:Annotated[int|None,Query(ge=0,le=100)]=None,location_precision:LocationPrecision|None=None,
            bbox:Annotated[str|None,Query(max_length=120)]=None,offset:Annotated[int,Query(ge=0,le=10000)]=0,
            limit:Annotated[int,Query(ge=1,le=100)]=50):
        try:
            query=FusionQuery(country_code=country_code,mode=mode,text=text,region=region,industry=industry,status=status,
                min_value=min_value,location_precision=location_precision,bbox=tuple(map(float,bbox.split(','))) if bbox else None,
                offset=offset,limit=limit)
        except ValueError:
            raise ApiError('fusion_invalid_query',422) from None
        return perform(request,lambda:service(principal).query(query))

    def require_scoring():
        if scoring is None:
            raise ApiError('fusion_scoring_unavailable',503)
        return scoring

    @app.get('/v1/lead-fusion/scoring', response_model=Envelope[dict])
    def scoring_read(request:Request,principal=read):
        return ok(request,require_scoring().read(principal,writable=allow_scoring_save))

    @app.post('/v1/lead-fusion/scoring', response_model=Envelope[dict])
    def scoring_save(body:ScoringRules,request:Request,principal=read):
        if not allow_scoring_save:
            raise ApiError('dev_local_safe_start_read_only',403)
        key,revision=operation_preconditions(request,revision_pattern=r'[a-z0-9][a-z0-9.-]{0,63}\+[a-f0-9]{12}')
        return ok(request,require_scoring().save(principal,key,revision,body))

    @app.get('/v1/lead-fusion/scoring/operations/{id}', response_model=Envelope[dict])
    def scoring_operation(id:UUID,request:Request,principal=read):
        return ok(request,require_scoring().operation(principal,str(id)))

    @app.get('/v1/lead-fusion/{id}', response_model=Envelope[dict])
    def fusion_detail(id:UUID,request:Request,principal=read):
        def detail():
            row=service(principal).detail(str(id))
            if formal and row['enterprise_id']:
                row['can_admit']=formal.preview(principal,row['enterprise_id'])['eligible']
            return row
        return perform(request,detail)

    @app.middleware('http')
    async def fusion_no_cache(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith(('/v1/lead-fusion','/v1/formal-leads')):
            response.headers['Cache-Control']='no-store'
        return response

    return service
