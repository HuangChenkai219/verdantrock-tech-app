"""User-selected CSV only. No path, network client, issuer or Worker dispatch."""
import hashlib
import json
import tempfile
import asyncio
from uuid import UUID

from fastapi import Depends, Request
from starlette.concurrency import run_in_threadpool
from pydantic import ValidationError

from .auth import ApiError
from .contracts import Envelope

MAXIMUM=128*1024*1024
PREFIX='/v1/experience/acra-csv'


def install(app, *, require, ok):
    admin=Depends(require('administration'))

    def management(actor):
        service=app.state.management
        if service is None:raise ApiError('acra_csv_unconfigured',503)
        with service.connect() as con:service._actor(con,actor,admin=True)
        if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
        return service

    def view(row):
        # Never return arbitrary CSV columns, file bytes or the internal rows.
        value=row['value'];payload=value.get('payload',value)
        return dict(id=row['id'],revision=row['revision'],kind=row['kind'],
            sha256=value.get('sha256'),file_sha256=payload.get('file_sha256'),
            projection_sha256=payload.get('projection_sha256'),statistics=payload.get('statistics'),
            metadata=payload.get('metadata'),synthetic=payload.get('synthetic'),
            source_version=payload.get('source_version'),retention_until=payload.get('retention_until'),
            state='PENDING_INDEPENDENT_SOURCE_REVIEW',sealed=False,worker_submitted=False,
            authenticity='user_attested_not_independently_verified',production_authorized=False)

    def invoke(call):
        try:return call()
        except (ValueError,ValidationError):raise ApiError('acra_csv_validation_failed',422) from None

    @app.get(PREFIX+'/catalog',response_model=Envelope[dict])
    def catalog(request:Request,principal=admin):
        management(principal)
        from ..lead_collection.acra_datastore_schema import DATASET_ID,COLUMNS
        from ..lead_collection.acra_csv import registered_asset
        from ..b2b_sources.acra.config import load_acra
        from ..b2b_sources.acra.adapter import rights_for
        from datetime import datetime,timezone
        grant=rights_for(load_acra(app.state.settings.config_dir),DATASET_ID)
        rights_allowed=(set(grant.fields)=={'company_name'} and grant.retention=='permitted' and
            grant.commercial_internal=='permitted' and grant.reviewed_at<=datetime.now(timezone.utc) and
            (grant.expires_at is None or datetime.now(timezone.utc)<grant.expires_at))
        enabled=getattr(app.state,'acra_csv_workspace_enabled',False)
        return ok(request,dict(dataset_id=DATASET_ID,source_url=f'https://data.gov.sg/datasets/{DATASET_ID}/view',
            license_url='https://data.gov.sg/open-data-licence',maximum_file_bytes=MAXIMUM,
            maximum_rows=1000000,maximum_candidates=10,encoding='UTF-8 / UTF-8 BOM',
            internal_identity_fields=list(COLUMNS.values()),allowed_business_fields=['company_name'],
            registered_asset=registered_asset(),can_receive_real=rights_allowed and enabled,
            reception=dict(rights_allowed=rights_allowed,workspace_enabled=enabled,session_allowed=True,
                service_configured=True,blocked_reason='csv_workspace_write_disabled' if not enabled else
                    'csv_source_rights_insufficient' if not rights_allowed else None),
            can_download=False,can_auto_seal=False,production_authorized=False,
            required_next_steps=['independent_source_and_rights_review','new_business_seal_approval','existing_worker_publication_and_authority']))

    @app.get(PREFIX+'/imports',response_model=Envelope[dict])
    def imports(request:Request,principal=admin):
        service=management(principal)
        page=service.list('acra_csv_pending',limit=100)
        return ok(request,dict(items=[view(r) for r in page['items'] if r['owner']==principal.employee_id],
            partial=page.get('next_offset') is not None))

    @app.get(PREFIX+'/imports/{id}',response_model=Envelope[dict])
    def detail(id:UUID,request:Request,principal=admin):
        service=management(principal);row=service.get(str(id))
        if row['kind']!='acra_csv_pending' or row['owner']!=principal.employee_id:raise ApiError('not_found',404)
        from ..lead_collection.acra_csv import csv_review_subject
        return ok(request,{**view(row),'review':invoke(lambda:csv_review_subject(service,principal,str(id),app.state.settings.config_dir))})

    @app.get(PREFIX+'/operations/{key}',response_model=Envelope[dict])
    def receipt(key:UUID,request:Request,principal=admin):
        service=management(principal)
        from ..lead_collection.acra_csv import csv_receipt
        return ok(request,invoke(lambda:csv_receipt(service,principal,str(key))))

    @app.post(PREFIX+'/receive',response_model=Envelope[dict],openapi_extra={
        'requestBody':{'required':True,'content':{'text/csv':{'schema':{'type':'string','format':'binary'}}}},
        'parameters':[{'in':'header','name':'X-ACRA-CSV-Metadata','required':True,'schema':{'type':'string','maxLength':4096},'description':'CsvMetadata JSON; fixed dataset/source/licence, declared download time/version and origin classification; never a path.'},
            {'in':'header','name':'X-Content-SHA256','required':True,'schema':{'type':'string','pattern':'^[a-f0-9]{64}$'}},
            {'in':'header','name':'Idempotency-Key','required':True,'schema':{'type':'string','format':'uuid'}}]})
    async def receive(request:Request,principal=admin):
        service=management(principal)  # Authentication/current RBAC before body consumption.
        if not getattr(app.state,'acra_csv_workspace_enabled',False):
            raise ApiError('csv_workspace_write_disabled',403)
        from ..lead_collection.acra_csv import CsvMetadata,receive_csv,registered_asset,validate_registered_asset
        try:key=str(UUID(request.headers.get('idempotency-key','')))
        except ValueError:raise ApiError('idempotency_key_required',428) from None
        header=request.headers.get('x-acra-csv-metadata','')
        if not 0<len(header.encode())<=4096:raise ApiError('invalid_input',422)
        try:metadata=CsvMetadata.model_validate_json(header)
        except ValueError:raise ApiError('invalid_input',422) from None
        expected=request.headers.get('x-content-sha256','')
        if len(expected)!=64 or any(c not in '0123456789abcdef' for c in expected):raise ApiError('invalid_input',422)
        if metadata.classification=='user_supplied_official_claim':raise ApiError('csv_real_classification_required',422)
        if metadata.classification=='real_official_csv':
            asset=registered_asset()
            if request.headers.get('content-length')!=str(asset['size']):raise ApiError('csv_registered_file_mismatch',422)
            try:validate_registered_asset(dict(metadata=metadata.model_dump(mode='json'),file_sha256=expected,bytes=asset['size'],synthetic=False))
            except ValueError:raise ApiError('csv_registered_file_mismatch',422) from None
        size=0;digest=hashlib.sha256()
        # Anonymous OS temp, not a business file. Closed on cancellation or any
        # exception; only allowlisted pending projection is ever persisted.
        with tempfile.TemporaryFile(mode='w+b') as target:
            try:
                async with asyncio.timeout(30):
                    async for chunk in request.stream():
                        size+=len(chunk)
                        if size>MAXIMUM:raise ApiError('request_too_large',413)
                        digest.update(chunk);target.write(chunk)
            except TimeoutError:raise ApiError('acra_csv_upload_timeout',408) from None
            if not size or digest.hexdigest()!=expected:raise ApiError('acra_csv_integrity_failed',422)
            target.seek(0)
            row=await run_in_threadpool(invoke,lambda:receive_csv(service,principal,key,stream=target,metadata=metadata,
                config_dir=app.state.settings.config_dir))
        result=view(row);result['operation_id']=key
        return ok(request,result)
