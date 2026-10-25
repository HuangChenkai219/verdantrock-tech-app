"""Host-only bounded capture reception; no network, upload, transport or issuer.

The authenticated host reviewer owns provenance classification. Hashes prove
integrity, not remote authenticity. A real capture also needs independent owner
authorization/current protocol review; this module cannot obtain either.
"""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import json,re
from pathlib import Path
from typing import Literal
from uuid import UUID
from contextlib import contextmanager

from pydantic import Field
from ..api.auth import ApiError
from ..b2b_sources.models import SafeModel,RightsGrant
from ..b2b_sources.acra.config import load_acra
from ..b2b_sources.acra.models import ACRAEnterprise
from ..b2b_sources.acra.adapter import rights_for
from ..b2b_sources.acra.service import _check_projection
from ..b2b_sources.acra.filtered_download import DATASET_ID
from ..b2b_sources.acra.filtered_transport import audit_metadata,parse_projected_csv,download_body,validate_download_url,_strict_json
from .contracts import fingerprint,stable_id
from .provider_protocol import ProviderRecord,ProviderBatch,SourceRights

RIGHTS=('commercial_internal','b2b_prospecting','crm_storage','csv_export','retention')
META=f'https://api-production.data.gov.sg/v2/public/api/datasets/{DATASET_ID}/metadata'
BASE=f'https://api-open.data.gov.sg/v1/public/api/datasets/{DATASET_ID}'
LIMITS=(262144,262144,65536,65536,262144,2097152)


class CaptureStep(SafeModel):
    method:Literal['GET']
    url_sha256:str=Field(pattern='^[a-f0-9]{64}$')
    body_hash:str|None=None
    http_status:int
    sha256:str=Field(pattern='^[a-f0-9]{64}$')
    response_bytes:int=Field(ge=0,le=2097152)
    complete:bool


class CapturePolicy(SafeModel):
    request_id:UUID
    synthetic:bool
    captured_at:datetime
    expires_at:datetime
    owner_reference:str=Field(min_length=20,max_length=1000)
    protocol_review:Literal['synthetic_fixture','current_official_verified']
    authorization_request_id:UUID|None=None
    receipts:list[CaptureStep]=Field(min_length=6,max_length=6)


def current_rights(record,grant,config):
    current=rights_for(config,record.dataset_id)
    if current.model_dump()!=grant.model_dump():raise ValueError('current_rights_changed')
    now=datetime.now(timezone.utc)
    if (grant.reviewed_at>now or grant.expires_at and grant.expires_at<=now
            or set(grant.fields)!={'company_name'} or grant.retention!='permitted'):
        raise ValueError('current_rights_denied')
    _check_projection(record,grant,config)


def capture_authority(management,reviewed_by,policy,source_version,now):
    if policy.authorization_request_id is None:raise ValueError('capture_authority_required')
    approval=management.get(str(policy.authorization_request_id));request=approval['value'].get('request',{})
    scope=request.get('scope',{})
    if (approval['kind']!='authorization_request' or approval['value'].get('status')!='approved_non_executable'
            or approval['owner']==reviewed_by or scope.get('country_code')!='SG' or scope.get('providers')!=['sg_acra']
            or scope.get('purposes')!=['registry_identity'] or scope.get('industries')!=['ready_mix_concrete_manufacturer']
            or request.get('license_reference')!=policy.owner_reference
            or request.get('source_version')!=source_version or request.get('maximum_requests')!=len(policy.receipts)
            or request.get('maximum_daily_requests',0)<len(policy.receipts) or request.get('maximum_cost_microusd')!=0
            or not datetime.fromisoformat(request['valid_from'])<=policy.captured_at<datetime.fromisoformat(request['valid_until'])
            or not datetime.fromisoformat(request['valid_from'])<=now<datetime.fromisoformat(request['valid_until'])):
        raise ValueError('capture_authority_scope')
    return approval['revision']


def receive_capture(management,actor,key,*,responses,policy,config_dir):
    try:return _receive_capture(management,actor,key,responses=responses,policy=policy,config_dir=config_dir)
    except ValueError:
        # Existing audit owner; never log raw columns, signed URL or credentials.
        with management.connect(True) as con:
            management._actor(con,actor,admin=True)
            management._audit(con,actor.employee_id,None,'acra_capture_validation','invalid_capture')
        raise


def capture_receipt(management,actor,key):
    """Host lookup of the original command only, independent of current grants."""
    if not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',key):raise ApiError('invalid_input',422)
    with management.connect() as con:
        management._actor(con,actor,admin=True)
        if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
        row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(actor.employee_id,key)).fetchone()
        if row is None:return dict(state='not_found',operation_id=key)
        receipt=json.loads(row[0])
        if receipt.get('kind')!='acra_observation_seal':raise ApiError('not_found',404)
        value=receipt['value']
        return dict(state='completed',operation_id=key,capture_id=receipt['id'],sha256=value['sha256'],synthetic=value['payload']['synthetic'])


def _receive_capture(management,actor,key,*,responses,policy,config_dir):
    """Explicit trusted host only. No public path/URL/body or production write API.

    Keep raw nine-column bytes transient. Existing management command owns the
    atomic immutable seal, idempotency receipt and audit. New grant not issued.
    """
    with management.connect() as con:management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
    policy=CapturePolicy.model_validate(policy);now=datetime.now(timezone.utc)
    if (not policy.captured_at<=now<policy.expires_at or (policy.expires_at-policy.captured_at).total_seconds()>3600
            or policy.synthetic!=(policy.protocol_review=='synthetic_fixture')):raise ValueError('capture_review_required')
    if (type(responses) is not list or len(responses)!=6 or any(type(b) is not bytes or len(b)>lim for b,lim in zip(responses,LIMITS))
            or sum(map(len,responses))>3145728):raise ValueError('capture_limit')
    for step,raw,status in zip(policy.receipts,responses,(200,200,201,201,200,200)):
        if not step.complete or step.http_status!=status or step.response_bytes!=len(raw) or sha256(raw).hexdigest()!=step.sha256:
            raise ValueError('capture_receipt_mismatch')
    first,last=(audit_metadata(_strict_json(responses[n]))[0] for n in (1,4))
    if (first.model_dump()!=last.model_dump() or first.dataset_id!=DATASET_ID or first.name!="ACRA Information on Corporate Entities ('C')"
            or not first.release_at or first.release_at>policy.captured_at):raise ValueError('source_version_or_schema_changed')
    approval_revision=None
    if not policy.synthetic:
        # A flag or a plausible CSV is not real admission. Reuse independent
        # existing business approval plus host-reviewed provenance/owner reference.
        # This approval is NON-executable: it never authorizes an external request.
        approval_revision=capture_authority(management,actor.employee_id,policy,first.release_at.isoformat(),now)
    initiation,poll=(_strict_json(responses[n]) for n in (2,3))
    if (type(initiation.get('code')) is not int or initiation['code']!=0 or not isinstance(initiation.get('data'),dict)
            or not isinstance(initiation['data'].get('message'),str) or type(poll.get('code')) is not int
            or poll['code']!=0 or not isinstance(poll.get('data'),dict) or poll['data'].get('status')!='SUCCESS'):raise ValueError('capture_not_ready')
    url=validate_download_url(poll.get('data',{}).get('url'))
    urls=['https://data.gov.sg/open-data-licence',META,BASE+'/initiate-download',BASE+'/poll-download',META,url]
    for n,(step,url) in enumerate(zip(policy.receipts,urls)):
        if step.url_sha256!=sha256(url.encode()).hexdigest() or step.body_hash!=(fingerprint(download_body()) if n in (2,3) else None):
            raise ValueError('capture_request_scope')
    if not responses[0].strip():raise ValueError('licence_review_required')
    config=load_acra(config_dir)
    if config.ssic_version!='2025':raise ValueError('ssic_version_changed')
    records,stats=parse_projected_csv(responses[-1],config,observed_at=policy.captured_at,source_release_at=first.release_at,
        synthetic=policy.synthetic,dataset_id=DATASET_ID,side='primary',code='23951',max_records=10)
    if stats['sample_truncated'] or not 1<=len(records)<=10 or len(records)!=stats['sample_rows']:raise ValueError('capture_row_limit_or_invalid')
    grant=rights_for(config,DATASET_ID)
    for record in records:current_rights(record,grant,config)
    value=dict(version=1,origin='synthetic_capture_test' if policy.synthetic else 'reviewed_acra_new_capture',
        synthetic=policy.synthetic,source_version=first.release_at.isoformat(),dataset_id=DATASET_ID,
        source_request_id=str(policy.request_id),captured_at=policy.captured_at.isoformat(),
        retention_until=min(policy.captured_at+timedelta(days=30),grant.expires_at or policy.captured_at+timedelta(days=30)).isoformat(),
        receipt=policy.model_dump(mode='json'),sealed_by=actor.employee_id,capture_approval_revision=approval_revision,schema_hash=fingerprint(first.model_dump(mode='json')),
        rows=[dict(registry=r.model_dump(mode='json'),grant=grant.model_dump(mode='json')) for r in records],
        new_real_collection=not policy.synthetic,external_requests_by_reception=0,production_authorized=False)
    digest=fingerprint(value)
    def work(con,row):return management._insert(con,'acra_observation_seal',actor.employee_id,
        dict(payload=value,sha256=digest),natural=('acra-capture:'+str(policy.request_id)) if policy.synthetic else 'acra-approved-capture:'+str(policy.authorization_request_id))
    return management._command(actor,key,None,'acra_observation_seal',None,dict(sha256=digest),work,admin=True)


class AcraReception:
    def __init__(self,management,capture_id,*,config_dir):
        self.management=management;self.root=management.path.resolve().parent;self.config_dir=Path(config_dir)
        self.capture_id=str(UUID(str(capture_id)));self.config=load_acra(config_dir)
        self.snapshot_id=stable_id('acra-reception-authority',str(management.path.resolve()))
        self.observation_id=self._payload()['sha256'];self.synthetic=self._payload()['payload']['synthetic']

    def _payload(self):
        row=self.management.get(self.capture_id);value=row['value']
        if row['kind']!='acra_observation_seal' or row['revision']!='0' or fingerprint(value['payload'])!=value['sha256']:
            raise ValueError('sealed_observation_changed')
        return value

    @contextmanager
    def admission_guard(self):
        """Serialize new-protocol review revocation with target admission.

        Hold the existing management BEGIN IMMEDIATE transaction (no writes)
        until the target transaction commits/rolls back. A revocation therefore
        commits either BEFORE admission validation or AFTER target commit.
        Original protocols retain their existing checks and locking behavior.
        """
        sealed=self._payload()['payload']
        if sealed.get('protocol')!='datastore_reviewed_projection':
            yield
            return
        from .acra_projection import projection_authority
        review=sealed['projection_review']
        with self.management.connect(True) as con:
            projection_authority(self.management,sealed['sealed_by'],sealed['review_subject'],
                review['authorization_id'],review['revision'],con=con,config_dir=self.config_dir)
            yield

    def _rows(self):
        sealed=self._payload()['payload']
        if datetime.fromisoformat(sealed['retention_until'])<=datetime.now(timezone.utc):raise ValueError('capture_retention_expired')
        if sealed.get('protocol')=='datastore_reviewed_projection':
            from .acra_projection import projection_authority
            review=sealed['projection_review'];subject=sealed['review_subject']
            if fingerprint(subject)!=review['subject_sha256']:raise ValueError('projection_subject_changed')
            try:projection_authority(self.management,sealed['sealed_by'],subject,review['authorization_id'],review['revision'],config_dir=self.config_dir)
            except ApiError:raise ValueError('projection_approval_changed') from None
        elif not sealed['synthetic']:
            from .acra_datastore import DatastorePolicy
            policy_type=DatastorePolicy if sealed.get('protocol')=='datastore_search' else CapturePolicy
            revision=capture_authority(self.management,sealed['sealed_by'],policy_type.model_validate(sealed['receipt']),sealed['source_version'],datetime.now(timezone.utc))
            if revision!=sealed['capture_approval_revision']:
                raise ValueError('capture_approval_changed')
        config=load_acra(self.config_dir)
        for row in sealed['rows']:
            r,g=ACRAEnterprise.model_validate(row['registry']),RightsGrant.model_validate(row['grant'])
            if r.synthetic!=sealed['synthetic']:raise ValueError('source_origin_changed')
            current_rights(r,g,config)
            yield r,g

    def batch(self,query,selection=None):
        if (query.provider!='sg_acra' or query.country_code!='SG' or query.purposes!=['registry_identity'] or query.budget.max_requests!=0
                or selection is None or selection.shard!='C' or selection.dataset_id!=DATASET_ID or selection.side!='primary' or selection.code!='23951'):
            raise ValueError('received_scope_denied')
        rows=[]
        for r,g in self._rows():
            if query.source_version and query.source_version!=r.source_version:raise ValueError('source_version_changed')
            rows.append(ProviderRecord(id=stable_id('acra-observation',r.source_record_id,r.source_version),provider='sg_acra',source_record_id=r.source_record_id,
                source_version=r.source_version,observed_at=r.last_observed_at,country_code='SG',region='',industry=query.industry,kind='registry_candidate',
                fields={'company_name':r.raw_company_name},source_url=r.facts['company_name'].source_url,synthetic=self.synthetic,registry=r,grant=g,
                rights=SourceRights(source_license=r.source_license,license_url=g.license_url,attribution='ACRA / data.gov.sg; received observation',
                    storage_partition='registry',scope='approved_acra_observation',**{k:getattr(g,k) for k in RIGHTS}),
                permitted_destinations=['synthetic_source_review'] if self.synthetic else ['source_review'],
                evidence_reference='acra-reception:'+self.capture_id+':'+self.observation_id,
                quality_flags=['synthetic_capture_test' if self.synthetic else 'reviewed_new_observation','registry_only','facility_unknown','sales_not_approved']))
        size=len(str(self._payload()).encode())
        if len(rows)>query.budget.max_records or size>query.budget.max_bytes:raise ValueError('received_budget_limit')
        return ProviderBatch(query_id=query.query_id,provider='sg_acra',fixture_id='acra-reception:'+self.capture_id,records=rows,scanned=len(rows),
            duplicates=0,rejected=0,bytes_read=size,strategy='approved_acra_observation',synthetic=self.synthetic)

    def verify(self,row):
        from .provider_protocol import ProviderQuery
        q=ProviderQuery(provider='sg_acra',country_code='SG',region='sg_west_tile8',bbox=(103,1,104,2),industry=row.industry,industry_priority=1,
            provider_priority=1,purposes=['registry_identity'],configuration_hash='0'*64,query_id=UUID(int=0),budget={'max_requests':0,'max_records':10,'max_bytes':2097152})
        from ..b2b_sources.acra.version_binding import FixedSelection
        expected=self.batch(q,FixedSelection(shard='C',dataset_id=DATASET_ID,side='primary',code='23951')).records
        if not any(r.model_dump()==row.model_dump() for r in expected):raise ValueError('sealed_observation_mismatch')

    def summary(self):
        value=self._payload()['payload'];blocked=[]
        try:allowed=len(list(self._rows()))
        except ValueError as error:allowed=0;blocked=[str(error)]
        return dict(capture_id=self.capture_id,sha256=self.observation_id,origin=value['origin'],synthetic=value['synthetic'],
            protocol=value.get('protocol','filtered_download'),statistics=value.get('statistics'),
            source_version=value['source_version'],dataset_id=DATASET_ID,source_request_id=value['source_request_id'],
            records=len(value['rows']),allowed_fields=['company_name'] if allowed else [],blocked_reasons=blocked,
            new_real_collection=value['new_real_collection'],external_execution_enabled=False,production_authorized=False)
