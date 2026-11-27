"""M1.3.2: bounded technical metadata, separate from business admission.

Only the existing ControlledHTTP and canonical UsageLedger send/reserve. Raw
footers and statistics never enter checkpoints/files. Unknown sensitive footer
reception is refused BEFORE requesting even the file markers, unless a precise
future approval explicitly covers that bounded content or independent evidence
already identifies a minimal footer. This module issues no such approval.
"""
from datetime import datetime,timezone
from hashlib import sha256
import io
import struct
from typing import Literal
from uuid import uuid5,NAMESPACE_URL

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import Field

from ...b2b_sources.models import SafeModel
from ...lead_collection.contracts import fingerprint
from ...providers import PLACE_DISCOVERY_COLUMNS
from . import TrialError
from .budget import Campaign,Approval,ROOT
from .http import ControlledHTTP,asset_valid
from .trial import execute as legacy_execute,preflight as legacy_preflight,prepare as legacy_prepare,verify as legacy_verify

MAX_FOOTER=2*1024**2


class MetadataApproval(Approval):
    task:str='m1_3_2'
    authorization_id:str=Field(pattern=r'^m1_3_2_[a-f0-9-]{36}$')
    approve_technical_metadata:bool=False
    approve_potentially_sensitive_footer:bool=False


class MetadataCampaign(Campaign):
    """New stable task identity; legacy IDs, hashes and consumed quota retained."""
    campaign_id=str(uuid5(NAMESPACE_URL,'verdantrock:m1.3.2:sg_west_tile8:overture'))
    task_name='m1_3_2'
    approval_model=MetadataApproval
    discovery_checkpoint='waiting_metadata_admission'

    @staticmethod
    def scope_hash():
        return fingerprint(dict(parent_business_scope=Campaign.scope_hash(),protocol='m1_3_2_metadata_v1',
            technical_attempts=3,discovery_attempts=5,footer_bytes=MAX_FOOTER,
            ranges=['head_4','tail_8','declared_footer'],assets=1,
            reception_default='deny_unknown_sensitive',business_admission='separate_required',
            raw_footer_storage=False,unselected_statistics_business_gate='deny',
            ambiguous_field_roots='deny',external_column_chunks='deny',unknown_embedded_metadata='deny'))

    @classmethod
    def check_approval(cls,approval):
        super().check_approval(approval)
        if not approval.approve_technical_metadata:raise TrialError('approval_required')

    def validate_reservation(self,operation,state,*,requested_range=None,url_key=None):
        # The existing reserve transaction already holds the writer lock.
        # Compare against committed approval, not mutable in-process flags.
        self.check_persisted_approval()
        phase=state.get('phase')
        if phase in {'prepared','discovery'}:
            limits={'stac':1,'licence':3,'directory':1}
            if operation not in limits:raise TrialError('phase_conflict')
            count=sum(c['operation']==operation for c in state['calls'])
            if len(state['calls'])>=5 or count>=limits[operation]:raise TrialError('request_limit')
        elif phase=='metadata':
            if operation!='range' or not state.get('technical_scope_hash'):raise TrialError('admission_required')
            if state.get('metadata_attempts',0)>=3:raise TrialError('metadata_limit')
            asset=state['assets'][0];size=asset['size'];count=state.get('metadata_attempts',0)
            expected=[[0,3],[size-8,size-1]]
            if count==2:
                length=state.get('metadata_footer_length',0)
                if not 0<length<=min(MAX_FOOTER,size-12):raise TrialError('unsafe_metadata')
                expected.append([size-8-length,size-9])
            if requested_range!=expected[count] or url_key!=sha256(asset['url'].encode()).hexdigest():
                raise TrialError('range_invalid')
            state['metadata_attempts']=state.get('metadata_attempts',0)+1
        elif phase=='data':
            summary=state.get('metadata_summary',{})
            if not summary.get('business_eligible') or not state.get('technical_scope_hash'):
                raise TrialError('admission_required')
            assets=state.get('assets',[])
            if (len(assets)!=1 or fingerprint(assets[0])!=summary.get('asset_binding') or
                state.get('footer_sha256')!={assets[0]['url']:summary['footer_sha256']}):raise TrialError('asset_changed')
            if operation not in {'stac','range'}:raise TrialError('phase_conflict')
        else:raise TrialError('phase_conflict')

    def check_persisted_approval(self):
        params=self.parameters()
        if (self.approval.model_dump(mode='json')!=params['approval'] or
            self.caps.model_dump()!=params['caps'] or params['scope_hash']!=self.scope_hash()):
            raise TrialError('scope_changed')


class TechnicalAdmission(SafeModel):
    release:str=Field(pattern=r'^[A-Za-z0-9_.-]{1,80}$')
    asset:dict
    document_sha256:dict[str,str]
    license_url:Literal['https://cdla.dev/permissive-2-0/']
    technical_use:Literal['unknown','permitted','denied']='unknown'
    reception_basis:Literal['unknown','independent_minimality_evidence','explicit_bounded_content_approval']='unknown'
    expected_footer_sha256:str|None=Field(default=None,pattern=r'^[a-f0-9]{64}$')
    evidence_reference:str=Field(min_length=20,max_length=1000)
    reviewer:str=Field(min_length=1,max_length=100)
    approved_at:datetime


def validate_technical(campaign:MetadataCampaign,value:TechnicalAdmission)->TechnicalAdmission:
    """Pure pre-request check. A checkbox is not evidence of actual user consent."""
    value=TechnicalAdmission.model_validate(value.model_dump())
    campaign.check_approval(campaign.approval)
    campaign.check_persisted_approval()
    state=campaign.snapshot()['state'];now=datetime.now(timezone.utc)
    if value.release!=state.get('release'):raise TrialError('source_version_changed')
    if value.asset not in state.get('discovered_assets',[]) or not asset_valid(value.asset,value.release):
        raise TrialError('url_denied')
    if value.approved_at.utcoffset() is None or value.approved_at>now:raise TrialError('admission_required')
    if value.document_sha256!=state.get('document_sha256') or value.technical_use!='permitted':
        raise TrialError('rights_denied')
    if value.reception_basis=='independent_minimality_evidence':
        if value.expected_footer_sha256 is None:raise TrialError('metadata_reception_unapproved')
    elif value.reception_basis=='explicit_bounded_content_approval':
        if not campaign.approval.approve_potentially_sensitive_footer:raise TrialError('metadata_reception_unapproved')
    else:raise TrialError('metadata_reception_unapproved')
    return value


def _schema_compatible(schema)->bool:
    """Conservative root types; downstream adapter still validates each record."""
    if set(PLACE_DISCOVERY_COLUMNS)-set(schema.names):return False
    checks={'id':pa.types.is_string,'version':pa.types.is_integer,'names':pa.types.is_struct,
        'basic_category':pa.types.is_string,'taxonomy':pa.types.is_struct,
        'addresses':pa.types.is_list,'sources':pa.types.is_list,'bbox':pa.types.is_struct,
        'operating_status':pa.types.is_string}
    return all(test(schema.field(name).type) for name,test in checks.items())


def inspect_footer(footer:bytes,tail:bytes)->dict:
    """Parse locally with bounded Thrift. Never serialize values or unknown names."""
    try:
        file=pq.ParquetFile(io.BytesIO(b'PAR1'+footer+tail),pre_buffer=False,
            thrift_string_size_limit=MAX_FOOTER,thrift_container_size_limit=50000)
        metadata=file.metadata;schema=file.schema_arrow
        if metadata.num_columns>512 or metadata.num_row_groups>4096:raise TrialError('unsafe_metadata')
        selected=set(PLACE_DISCOVERY_COLUMNS)
        unselected_statistics=False;external_chunks=False
        # A literal root named "names.private" is NOT a child of "names".
        # The legacy physical path matcher uses dots, so reject ambiguity before
        # the existing business reader can ever receive such an asset.
        ambiguous=any('.' in name or any(ord(c)<32 for c in name) for name in schema.names)
        for index in range(metadata.num_row_groups):
            group=metadata.row_group(index)
            for c in range(group.num_columns):
                column=group.column(c)
                if column.file_path:external_chunks=True
                # Presence is sufficient. Do not access or stringify min/max.
                if column.path_in_schema.split('.')[0] not in selected and column.statistics is not None:
                    unselected_statistics=True
        def field_metadata(field):
            if field.metadata:return True
            if pa.types.is_struct(field.type):return any(field_metadata(x) for x in field.type)
            if pa.types.is_list(field.type) or pa.types.is_large_list(field.type):return field_metadata(field.type.value_field)
            return False
        unknown_metadata=bool(set(metadata.metadata or {})-{b'ARROW:schema'}) or any(field_metadata(f) for f in schema)
        compatible=_schema_compatible(schema)
        return dict(footer_sha256=sha256(footer).hexdigest(),footer_bytes=len(footer),
            required_field_count=len(selected & set(schema.names)),schema_compatible=compatible,
            unselected_statistics_present=unselected_statistics,unknown_embedded_metadata=unknown_metadata,
            ambiguous_field_paths=ambiguous,external_chunk_paths_present=external_chunks,
            business_eligible=compatible and not any((unselected_statistics,unknown_metadata,ambiguous,external_chunks)))
    except TrialError:raise
    except Exception:raise TrialError('schema_incompatible') from None


def check_metadata(campaign,permission,*,sender=None,network_confirmed=False):
    from ..types import legacy_network_client
    if legacy_network_client(sender):raise TrialError('worker_execution_required')
    permission=validate_technical(campaign,permission)
    campaign.claim('waiting_metadata_admission')
    scope=fingerprint(dict(business_scope=campaign.scope_hash(),technical_admission=permission.model_dump(mode='json')))
    campaign.checkpoint('running',phase='metadata',assets=[permission.asset],technical_scope_hash=scope,
        technical_review=dict(reviewer=permission.reviewer,approved_at=permission.approved_at.isoformat(),
            evidence_reference=permission.evidence_reference))
    http=ControlledHTTP(campaign,sender=sender,network_confirmed=network_confirmed)
    asset=permission.asset;size=asset['size']
    try:
        def get(start,end):return http.get('range',asset['url'],byte_range=(start,end),asset=asset,max_bytes=end-start+1)
        head=get(0,3)
        if head!=b'PAR1':raise TrialError('response_format')
        tail=get(size-8,size-1)
        if tail[4:]!=b'PAR1':raise TrialError('response_format')
        length=struct.unpack('<I',tail[:4])[0]
        if not 0<length<=min(MAX_FOOTER,size-12):raise TrialError('unsafe_metadata')
        campaign.checkpoint('running',metadata_footer_length=length)
        footer=get(size-8-length,size-9)
        digest=sha256(footer).hexdigest()
        if permission.expected_footer_sha256 and digest!=permission.expected_footer_sha256:raise TrialError('asset_changed')
        summary=inspect_footer(footer,tail)
        summary['asset_binding']=fingerprint(asset)
        # Only fixed booleans/counts/hash leave memory. Raw footer is not a file.
        campaign.checkpoint('waiting_admission' if summary['business_eligible'] else 'blocked',
            phase='business_admission' if summary['business_eligible'] else 'metadata_rejected',metadata_summary=summary,
            footer_sha256={asset['url']:digest},
            metadata_reception_basis=permission.reception_basis,
            last_error=None if summary['business_eligible'] else 'unsafe_metadata')
    except TrialError as error:
        if not campaign.snapshot()['needs_reconciliation']:campaign.checkpoint('blocked',last_error=error.code)
        raise
    except Exception:
        if not campaign.snapshot()['needs_reconciliation']:campaign.checkpoint('blocked',last_error='schema_incompatible')
        raise TrialError('schema_incompatible') from None
    return campaign.snapshot()


def execute(campaign:MetadataCampaign,*,technical=None,admission=None,sender=None,network_confirmed=False):
    """Three explicit stages; metadata success cannot mint a business RightsGrant."""
    campaign.check_approval(campaign.approval)
    campaign.check_persisted_approval()
    from ...b2b_sources.acra.network_environment import network_permission
    if not campaign.approval.synthetic and network_permission(explicitly_authorized=network_confirmed)!='explicitly_authorized':
        raise TrialError('network_prohibited')
    phase=campaign.snapshot()['status']
    if phase=='prepared' and technical is None and admission is None:
        return legacy_execute(campaign,sender=sender,network_confirmed=network_confirmed)
    if phase=='waiting_metadata_admission' and technical is not None and admission is None:
        return check_metadata(campaign,technical,sender=sender,network_confirmed=network_confirmed)
    if phase=='waiting_admission' and admission is not None and technical is None:
        state=campaign.snapshot()['state'];summary=state.get('metadata_summary',{})
        if (not summary.get('business_eligible') or admission.assets!=state.get('assets') or
            admission.footer_sha256!=state.get('footer_sha256')):raise TrialError('admission_required')
        return legacy_execute(campaign,admission=admission,sender=sender,network_confirmed=network_confirmed)
    raise TrialError('execution_claimed' if phase not in {'waiting_admission','waiting_metadata_admission'} else 'admission_required')


def preflight(root=ROOT):
    value=legacy_preflight(root)
    value.update(scope_hash=MetadataCampaign.scope_hash(),parent_scope_hash=Campaign.scope_hash(),
        protocol='m1_3_2_metadata_v1',execution_ready=False,
        technical_metadata=dict(max_attempts=3,max_footer_bytes=MAX_FOOTER,raw_storage=False,
            requires_separate_reception_approval=True),
        phases=['prepared','discovery','waiting_metadata_admission','metadata','waiting_admission','data','completed_or_partial'])
    value['blockers']=['new_m1_3_2_explicit_approval_required','technical_content_reception_unapproved',
        'http_entity_byte_metric_requires_confirmation','current_release_and_assets_unverified',
        'current_licence_and_map_permission_unapproved','existing_global_daily_limit_is_5']
    return value


def prepare(directory,approval,*,authority=None):
    return legacy_prepare(directory,approval,authority=authority,campaign_type=MetadataCampaign)


def verify(campaign:MetadataCampaign)->dict:
    """Read-only consistency, not an authorization/repair or quota refund API."""
    result=legacy_verify(campaign);state=result['state'];calls=state['calls']
    with campaign.ledger.connect() as con:
        usage=con.execute('SELECT id,provider,operation FROM provider_usage WHERE run_id=?',(campaign.run_id,)).fetchall()
    journal=[(c.get('usage_id'),'overture',c['operation']) for c in calls]
    result['ledger_consistent']=(len(journal)==len(set(x[0] for x in journal)) and sorted(journal)==sorted(usage)
        and result['requests']==len(calls) and state.get('metadata_attempts',0)<=3)
    suggestions=state.get('association_suggestions')
    result['metrics']=dict(http_attempts=result['requests'],actual_external_http_attempts=0 if result['synthetic'] else result['requests'],
        observed_entity_bytes=state['bytes_received'],conservative_byte_charge=state['byte_charge'],
        entity_total_complete=not result['needs_reconciliation'] and all(c['status']=='ok' for c in calls),
        scanned_records=state['scanned'],qualified_places=state['places'],relationship_suggestions=suggestions,
        unknown_relationship_suggestions=suggestions,independently_confirmed_links=state.get('independent_confirmed_links'),
        persisted_relationships_created=0,regional_coverage='unknown')
    return result
