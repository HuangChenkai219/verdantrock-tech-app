"""One Datastore response -> existing immutable observation, never a live client.

Documentation confirms query syntax, not actual field compatibility or rights.
No metadata/download/pagination calls are made or invented here.
"""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from urllib.parse import urlencode
from uuid import UUID
from typing import Literal
from pydantic import Field
from ..b2b_sources.models import SafeModel
from ..b2b_sources.acra.adapter import ACRAAdapter,rights_for,ACRAError,valid_uen
from ..b2b_sources.acra.config import load_acra
from ..b2b_sources.acra.models import DatasetSchema
from .acra_reception import CaptureStep,current_rights,capture_authority
from .contracts import fingerprint
from .acra_datastore_schema import DATASET_ID,COLUMNS,DatastoreValidationError,validate_envelope,requested_projection


def request_plan():
    import json
    endpoint='https://data.gov.sg/api/action/datastore_search'
    parameters=dict(resource_id=DATASET_ID,limit=10,offset=0,fields=','.join(COLUMNS.values()),
        filters=json.dumps(dict(primary_ssic_code='23951',entity_type_description='Local Company'),separators=(',',':')))
    return dict(method='GET',endpoint=endpoint,parameters=parameters,url=endpoint+'?'+urlencode(parameters),
        maximum_requests=1,maximum_response_bytes=262144,maximum_records=10,cost_usd='0',timeout_seconds=30,
        wall_timeout_seconds=35,retries=0,redirects=False,pagination=False,fallback=False,credentials=False,
        country_code='SG',ssic_version='2025',can_execute=False,status='READY_PENDING_OWNER_APPROVAL',
        dataset_release='unknown_in_search_response; page reports 2026-10-14',
        fields_verified_by_live_response=False,production_authorized=False)


class DatastorePolicy(SafeModel):
    request_id:UUID
    synthetic:bool
    captured_at:datetime
    expires_at:datetime
    owner_reference:str=Field(min_length=20,max_length=1000)
    protocol_review:Literal['synthetic_fixture','current_official_verified']
    authorization_request_id:UUID|None=None
    receipts:list[CaptureStep]=Field(min_length=1,max_length=1)


def receive_datastore(management,actor,key,*,response,policy,config_dir):
    from ..api.auth import ApiError
    with management.connect() as con:management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
    try:return _receive(management,actor,key,response,DatastorePolicy.model_validate(policy),config_dir)
    except ValueError:
        with management.connect(True) as con:management._audit(con,actor.employee_id,None,'acra_datastore_validation','invalid_capture')
        raise


def _receive(management,actor,key,raw,policy,config_dir):
    now=datetime.now(timezone.utc);step=policy.receipts[0]
    if (not policy.captured_at.tzinfo or not policy.expires_at.tzinfo or not policy.captured_at<=now<policy.expires_at
        or (policy.expires_at-policy.captured_at).total_seconds()>3600 or policy.synthetic!=(policy.protocol_review=='synthetic_fixture')):
        raise ValueError('capture_review_required')
    if type(raw) is not bytes or not 0<len(raw)<=262144:raise ValueError('capture_limit')
    digest=sha256(raw).hexdigest();plan=request_plan()
    if (not step.complete or step.http_status!=200 or step.response_bytes!=len(raw) or step.sha256!=digest
        or step.body_hash is not None or step.url_sha256!=sha256(plan['url'].encode()).hexdigest()):raise ValueError('capture_receipt_mismatch')
    value,rows,stats,grant=validate_response(raw,synthetic=policy.synthetic,observed_at=policy.captured_at,config_dir=config_dir)
    schema=DatasetSchema(dataset_id=DATASET_ID,name="ACRA Information on Corporate Entities ('C')",columns=COLUMNS)
    version='datastore-observation-sha256:'+digest
    for r in rows:r.source_version=version
    revision=None
    if not policy.synthetic:revision=capture_authority(management,actor.employee_id,policy,version,now)
    sealed=dict(version=1,protocol='datastore_search',origin='synthetic_datastore_test' if policy.synthetic else 'reviewed_acra_datastore_capture',
        synthetic=policy.synthetic,source_version=version,dataset_id=DATASET_ID,source_request_id=str(policy.request_id),
        captured_at=policy.captured_at.isoformat(),retention_until=min(policy.captured_at+timedelta(days=30),grant.expires_at or policy.captured_at+timedelta(days=30)).isoformat(),
        receipt=policy.model_dump(mode='json'),sealed_by=actor.employee_id,capture_approval_revision=revision,
        schema_hash=fingerprint(schema.model_dump(mode='json')),rows=[dict(registry=r.model_dump(mode='json'),grant=grant.model_dump(mode='json')) for r in rows],
        statistics=dict(fetched=stats['returned'],valid_candidates=len(rows),inactive_excluded=stats['inactive_excluded'],committed=0),
        new_real_collection=not policy.synthetic,external_requests_by_reception=0,production_authorized=False)
    seal_hash=fingerprint(sealed)
    def work(con,row):return management._insert(con,'acra_observation_seal',actor.employee_id,dict(payload=sealed,sha256=seal_hash),
        natural='acra-datastore:'+str(policy.request_id) if policy.synthetic else 'acra-approved-capture:'+str(policy.authorization_request_id))
    return management._command(actor,key,None,'acra_observation_seal',None,dict(sha256=seal_hash),work,admin=True)

def validate_response(raw,*,synthetic,observed_at,config_dir,allow_empty=False):
    value=validate_envelope(raw);result=value['result'];records=result['records']
    def fail(check,path,actual,code='datastore_filter_or_identity'):
        raise DatastoreValidationError(code,check,path,actual,raw=raw,value=value,layer='business',official_schema_valid=True)
    required=set(COLUMNS.values())
    if not required<={f['id'] for f in result['fields']}:
        fail('B001','$.result.fields',result['fields'])
    seen=set()
    for i,row in enumerate(records):
        path=f'$.result.records[{i}]'
        if not required<=set(row):fail('B001',path,row)
        if row['primary_ssic_code']!='23951':fail('B002',path+'.primary_ssic_code',row['primary_ssic_code'])
        if row['entity_type_description']!='Local Company':fail('B003',path+'.entity_type_description',row['entity_type_description'])
        if type(row['uen']) is not str or not valid_uen(row['uen']):fail('B004',path+'.uen',row['uen'],code='datastore_invalid_record')
        if row['uen'] in seen:fail('B005',path+'.uen',row['uen'])
        seen.add(row['uen'])
        for k in required:
            if type(row[k]) is not str or not row[k].strip():fail('B006',path+'.'+k,row[k],code='datastore_invalid_record')
    # Extra descriptors, _id, links and metadata never reach the domain adapter.
    projected=requested_projection(value)
    config=load_acra(config_dir)
    if config.ssic_version!='2025':raise ValueError('ssic_version_changed')
    schema=DatasetSchema(dataset_id=DATASET_ID,name="ACRA Information on Corporate Entities ('C')",columns=COLUMNS)
    try:rows,stats=ACRAAdapter(config,synthetic=synthetic).parse_page(projected,schema,side='primary',code='23951',limit=10,offset=0,observed_at=observed_at)
    except ACRAError as error:fail('B007','$.result.records',records,code=error.code)
    if stats['invalid']:fail('B007','$.result.records',records,code='datastore_invalid_record')
    if not rows and not allow_empty:raise ValueError('no_eligible_active_candidates')
    grant=rights_for(config,DATASET_ID)
    for record in rows:current_rights(record,grant,config)
    return projected,rows,stats,grant
