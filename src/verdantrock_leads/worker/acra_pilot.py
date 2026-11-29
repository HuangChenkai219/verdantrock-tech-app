"""Single-run authority and transport for the ACRA C pilot."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

from ..b2b_sources.acra.filtered_transport import DATASET_ID, collection_download_body, download_body, validate_download_url
from ..b2b_sources.acra.pilot_rights import CandidateObservationRights
from ..api.auth import ApiError
from ..lead_collection.contracts import fingerprint, stable_id
from ..management.owner_runtime import current_windows_sid_sha256
from .contracts import WorkerError


# No startup flag, renderer value or approval record can turn on live sending.
# A separately reviewed deployment must activate this specific transport.
LIVE_ACRA_C_ENABLED = False
LIMITS = dict(api_requests=5, total_requests=6, polls=2, file_requests=1, bytes=2*1024*1024,
              rows=20, interval_seconds=13, cost_microusd=0, retries=0)
ISSUER = 'https://dev-local.verdantrock.invalid/windows-owner/v1'
PILOT_DECISION_COMMAND = 'acra_c_pilot_review'
PILOT_CANDIDATE_DB = 'acra-c-pilot-candidates.sqlite3'
PILOT_PROTOCOL_DB = 'acra-c-pilot-protocol.sqlite3'
READINESS_PILOT = 'OSS-01.5.2.3'
SUCCESSOR_PILOT = 'OSS-01.5.2.7'
DOWNLOAD_COMMAND = 'acra_c_pinned_download'
DISCOVERY_OPERATION = 'acra_c_metadata_discovery'
SUCCESSOR_METADATA_NOT_BEFORE = '2026-11-25T00:00:00+00:00'
DECISION_FIELDS = {
    'source_rights': ('source_page','licence_version','purposes','candidate_rights','observation_rights','reviewed_source_policy_sha256'),
    'data_scope': ('dataset_id','columns','filters','retention_until'),
    'execution': ('execution_id','worker_authority_id','worker_path','worker_scope_hash','authorization_id',
                  'candidate_path','protocol_path','limits','expires_at','live_version','schema_sha256'),
}


def decision_parts(draft):
    parts = {name:{key:draft[key] for key in keys} for name,keys in DECISION_FIELDS.items()}
    if draft.get('pilot')==SUCCESSOR_PILOT:
        parts['data_scope']['historical_schema_reference'] = draft['historical_schema_reference']
        parts['data_scope']['storage_policy'] = draft['storage_policy']
        parts['execution']['execution_policy'] = draft['execution_policy']
    return parts


def successor_execution_policy():
    return dict(mode='manual_once', maximum_runs=1, plan_enabled=False,
                recurring_schedule=False, standing_grant=False, global_recover=False,
                metadata_not_before=SUCCESSOR_METADATA_NOT_BEFORE)


def successor_storage_policy(rights):
    fields = {column: 'isolated_candidate_and_observation' for column in rights.source_fields}
    return dict(candidate_fields=fields, raw_response='encrypted_after_projection_admission',
                rejected_projection='memory_and_digest_only', crm=False, csv_export=False, redistribution=False)


def readiness_plan_id(authority_id, pilot=READINESS_PILOT):
    if pilot not in {READINESS_PILOT, SUCCESSOR_PILOT}:
        raise ValueError('acra_readiness_plan_scope')
    return stable_id('acra-c-readiness-plan', pilot, authority_id)


def readiness_spec(anchor_date):
    from .contracts import TaskSpec
    return TaskSpec(scope=dict(country_code='SG',region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'],purposes=['registry_identity'],providers=['sg_acra']),
        provider='sg_acra',handler='provider',timeout_seconds=240,
        acra_selection=dict(shard='C',dataset_id=DATASET_ID,side='primary',code='23951'),
        schedule=dict(timezone='Asia/Singapore',local_time='09:00:00',anchor_date=anchor_date),
        limits=dict(max_requests=LIMITS['total_requests'],max_records=LIMITS['rows'],
                    max_bytes=LIMITS['bytes'],max_cost_usd='0'))


class PilotAuthority:
    """Read and verify existing Management decisions and the same Owner session."""
    def __init__(self, management, employee_id, operation_id):
        self.management, self.employee_id, self.operation_id = management, employee_id, operation_id

    def validate(self, context):
        now = datetime.now(timezone.utc)
        pinned = type(self) is PinnedPilotAuthority
        with self.management.connect() as con:
            row = con.execute('SELECT result,digest FROM commands WHERE actor=? AND operation_id=?',
                              (self.employee_id,self.operation_id)).fetchone()
            if row is None:
                raise WorkerError('authorization_missing')
            result = json.loads(row[0]); scope = result.get('scope', {})
            scope_sha = fingerprint(scope)
            command = fingerprint(dict(action=PILOT_DECISION_COMMAND,target=None,
                                       payload={'scope_sha256':scope_sha},revision=None))
            if (row['digest'] != command or scope_sha != result.get('scope_sha256')
                    or scope.get('operation_id') != self.operation_id
                    or scope.get('owner_employee_id') != self.employee_id or scope.get('profile') != 'DEV_LOCAL'
                    or scope.get('pilot') not in ({READINESS_PILOT, SUCCESSOR_PILOT} if pinned else {'OSS-01.5.2.2'})
                    or context.execution_id != scope.get('execution_id')
                    or context.run['scope_hash'] != scope.get('worker_scope_hash')
                    or context.run['authorization_id'] != (self.grant_id if pinned else scope.get('authorization_id'))
                    or pinned and (context.run['plan_id'] != scope.get('plan_id')
                        or readiness_plan_id(context.service.authority_id, scope['pilot'])!=scope['plan_id'])
                    or context.run['trigger_kind'] != 'manual'
                    or context.service.authority_id != scope.get('worker_authority_id')
                    or str(context.service.path) != scope.get('worker_path')
                    or str(self.management.path) != scope.get('management_path')
                    or self.management.path.parent != context.service.path.parent
                    or scope.get('dataset_id') != DATASET_ID or scope.get('limits') != LIMITS
                    or scope.get('candidate_path') != str(self.management.path.parent/PILOT_CANDIDATE_DB)
                    or scope.get('protocol_path') != str(self.management.path.parent/PILOT_PROTOCOL_DB)):
                raise WorkerError('authorization_scope')
            employee_row = self.management.get(self.employee_id, con=con)
            employee = employee_row['value']
            owners = con.execute("SELECT owner,value,natural_key FROM objects WHERE kind='owner_identity' LIMIT 2").fetchall()
            owner = owners[0] if len(owners) == 1 else None
            identity = json.loads(owner['value']) if owner else {}
            subject = fingerprint(dict(issuer=ISSUER, workspace=Path(self.management.path).parent.name,
                                       sid_sha256=current_windows_sid_sha256()))
            session = con.execute("SELECT expires_at FROM sessions WHERE employee_id=? AND token_hash=? AND revoked=0",
                                  (self.employee_id,result.get('session_binding_sha256'))).fetchone()
            if (not owner or owner['owner'] != self.employee_id or owner['natural_key'] != 'dev-local-windows-owner-v1'
                    or identity.get('employee_id') != self.employee_id or identity.get('revoked') is not False
                    or identity.get('workspace_sid_binding') != subject or employee_row['kind'] != 'employee'
                    or employee.get('issuer') != ISSUER or employee.get('subject') != subject
                    or employee.get('role')!='admin' or not employee.get('enabled') or 'SG' not in employee.get('countries',())
                    or not session or datetime.fromisoformat(session[0]) <= now
                    or not pinned and datetime.fromisoformat(scope['expires_at']) <= now):
                raise WorkerError('authorization_expired')
            expected = decision_parts(scope)
            decisions = result.get('decisions', [])
            if len(decisions)!=len(expected) or {x.get('action') for x in decisions}!=set(expected):
                raise WorkerError('authorization_missing')
            for entry in decisions:
                try:
                    decision=self.management.get(entry['id'], con=con)
                except ApiError:
                    raise WorkerError('authorization_missing') from None
                value=decision['value']
                if (decision['kind']!='acra_c_pilot_decision' or decision['revision']!='0'
                        or decision['owner']!=self.employee_id or value['scope_sha256']!=scope_sha
                        or value['operation_id']!=self.operation_id or value['action']!=entry['action']
                        or value['data']!=expected[entry['action']]):
                    raise WorkerError('authorization_scope')
        body=download_body(live_company_only=True)
        try:
            rights=CandidateObservationRights.model_validate(scope['observation_rights'])
            rights.require_current(now)
        except (ValueError, KeyError):
            raise WorkerError('source_rights') from None
        if (scope['columns'] != body['columnNames'] or scope['filters'] != body['filters']
                or scope['candidate_rights'] != rights.grant.model_dump(mode='json')):
            raise WorkerError('authorization_scope')
        if scope['pilot']==SUCCESSOR_PILOT and (
                scope.get('execution_policy')!=successor_execution_policy()
                or scope.get('storage_policy')!=successor_storage_policy(rights)):
            raise WorkerError('authorization_scope')
        return scope, rights


class PinnedPilotAuthority(PilotAuthority):
    """A fresh single-run decision bound to the already-consumed metadata slot."""
    def __init__(self, management, employee_id, operation_id, download_operation):
        super().__init__(management,employee_id,operation_id)
        self.download_operation=download_operation
        self.grant_id='acra_c_download_'+download_operation

    def validate(self, context):
        from ..b2b_sources.acra.batch import BatchStore, signature

        scope,rights=super().validate(context)
        with self.management.connect() as con:
            row=con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                            (self.employee_id,self.download_operation)).fetchone()
            if not row:raise WorkerError('authorization_missing')
            result=json.loads(row['result']); decision=self.management.get(result['id'],con=con)
            value=decision['value']; payload=value['payload']
            expected=fingerprint(dict(action=DOWNLOAD_COMMAND,target=None,payload=payload,revision=None))
            audit=con.execute('SELECT id FROM audit WHERE actor=? AND target=? AND action=? AND result=\'success\'',
                              (self.employee_id,decision['id'],DOWNLOAD_COMMAND)).fetchall()
            if (row['digest']!=expected or decision['owner']!=self.employee_id or decision['revision']!='0'
                    or decision['kind']!='acra_c_pinned_download_grant' or result.get('authorization_id')!=self.grant_id
                    or value['authorization_id']!=self.grant_id or payload['scope_sha256']!=fingerprint(scope)
                    or payload['execution_id']!=context.execution_id or payload['plan_id']!=scope['plan_id']
                    or payload['requests']!={'initiate_download':1,'poll_download':2,'metadata':1,'download_file':1}
                    or payload['retention_until']!=scope['retention_until']
                    or len(audit)!=1
                    or datetime.fromisoformat(value['valid_until'])<=datetime.now(timezone.utc)):
                raise WorkerError('authorization_scope')
        with BatchStore(scope['protocol_path']).connect() as con:
            prior=con.execute('''SELECT b.locked_hash,s.initial_schema_json,s.initial_call_id
                FROM version_batches b JOIN version_selections s ON s.authorization_id=b.authorization_id
                WHERE b.execution_id=? AND b.phase='metadata_locked' AND s.selection_index=0''',
                (context.execution_id,)).fetchone()
        if not prior or prior['locked_hash']!=payload['binding_sha256']:raise WorkerError('source_version_changed')
        snapshot=json.loads(prior['initial_schema_json'])
        if (signature(snapshot)!=prior['locked_hash'] or snapshot['snapshot_id']!=payload['snapshot_id']
                or snapshot['scope_sha256']!=fingerprint(scope) or snapshot['api_budget_remaining']!=4):
            raise WorkerError('source_version_changed')
        with context.service.store.connect() as con:
            used=con.execute('SELECT id,status,cost_microusd FROM provider_usage WHERE run_id=? AND operation=?',
                             (context.execution_id,DISCOVERY_OPERATION)).fetchall()
        if [tuple(row) for row in used]!=[(snapshot['usage_ledger_call_id'],'ok',0)]:raise WorkerError('request_budget')
        return scope | {'pinned_snapshot':snapshot,'binding_sha256':prior['locked_hash'],'prior_call_id':prior['initial_call_id'],
                        'live_authorization':self.grant_id},rights


class FilteredDownloadTransport:
    """Closed per-run wire. The underlying client never sees unapproved inputs."""
    def __init__(self, approval, *, offline=None):
        from .acra_provider import OfflineAcraTransport
        from .collection_live import CollectionLiveApproval
        from .observed_live import ObservedLiveApproval
        if (type(approval) not in {PilotAuthority,PinnedPilotAuthority,ObservedLiveApproval,CollectionLiveApproval}
                or offline is not None and (type(offline) is not OfflineAcraTransport
                                            or type(approval) in {ObservedLiveApproval,CollectionLiveApproval})):
            raise WorkerError('real_network_disabled')
        self.approval,self.offline=approval,offline
        self.context=None
        self.issued_url=None
        self.used=set()
        self.attempts={'api':0,'poll_download':0,'download_file':0}
        self.scope=None
        self.rights=None
        self.last_send=None
        self.observed_flow=None

    @property
    def synthetic(self):
        return self.offline is not None

    @property
    def pinned(self):
        return type(self.approval) is PinnedPilotAuthority

    @property
    def observed(self):
        from .observed_live import ObservedLiveApproval
        return type(self.approval) is ObservedLiveApproval or self.collection

    @property
    def collection(self):
        from .collection_live import CollectionLiveApproval
        return type(self.approval) is CollectionLiveApproval

    def bind(self, context):
        if self.context is not None:
            raise WorkerError('unsafe_resume')
        scope,rights=self.check(context)
        self.context=context
        self.scope,self.rights=scope,rights
        return scope,rights

    def check(self, context):
        from ..b2b_sources.acra.adapter import rights_for
        from ..b2b_sources.acra.config import load_acra
        scope,rights=self.approval.validate(context)
        registry=context.service.provider_registry
        if (registry.adapter.transport is not self or str(registry.adapter.database)!=scope['candidate_path']
                or str(registry.adapter.store.path.resolve())!=scope['protocol_path']):
            raise WorkerError('authorization_scope')
        config=load_acra(Path(__file__).resolve().parents[3]/'config')
        base=rights_for(config,DATASET_ID)
        if not self.observed and scope['reviewed_source_policy_sha256']!=fingerprint(base.model_dump(mode='json')):
            raise WorkerError('source_rights')
        limits=context.service.authorization(context.run['authorization_id'])
        if (limits['maximum_runs']!=1 or limits['maximum_requests']>LIMITS['total_requests']
                or limits['maximum_requests_per_run']>LIMITS['total_requests']
                or limits['maximum_cost_microusd']!=0):
            raise WorkerError('request_budget')
        if not (self.synthetic or self.pinned or self.observed) and (not LIVE_ACRA_C_ENABLED or not scope.get('live_version')
                or not re.fullmatch(r'[0-9a-f]{64}', scope.get('schema_sha256') or '')):
            raise WorkerError('real_network_disabled')
        return scope, rights

    def require_bound(self, store, authorization_id):
        authority=getattr(store,'request_authority',None)
        if self.context is None or authority is None or authority.context is not self.context or authority.child_id!=authorization_id:
            raise WorkerError('authorization_scope')
        return self.approval.validate(self.context)

    def request(self, method, url, **options):
        if self.context is None or method!='GET' or not (self.synthetic or self.pinned or self.observed or LIVE_ACRA_C_ENABLED):
            raise WorkerError('real_network_disabled')
        self.approval.validate(self.context)
        self.context.check()
        operation=self._operation(url, options.get('json'))
        status, ticket = 'audit_reserved', None
        if self.observed:
            flow=self.observed_flow
            if flow is None or flow.context is not self.context or not flow.ticket:
                raise WorkerError('unsafe_resume')
            if self.last_send is not None:
                self.context.delay(max(0,LIMITS['interval_seconds']-(time.monotonic()-self.last_send)))
            flow.authority.start(flow.ticket)
            status, ticket = 'sending', flow.ticket
        with self.context.service.store.connect() as con:
            row=con.execute("""SELECT usage_id FROM worker_provider_calls
                WHERE run_id=? AND operation=? AND status=? AND (? IS NULL OR acra_call_id=?)
                ORDER BY usage_id DESC LIMIT 1""",(self.context.execution_id,operation,status,ticket,ticket)).fetchone()
        if not row or row[0] in self.used:
            raise WorkerError('unsafe_resume')
        is_file=operation=='download_file'
        if (is_file and self.attempts['download_file']>=LIMITS['file_requests']
                or not is_file and self.attempts['api']>=(4 if self.pinned else LIMITS['api_requests'])
                or operation=='poll_download' and self.attempts[operation]>=LIMITS['polls']):
            raise WorkerError('request_budget')
        self.attempts['api']+=int(not is_file)
        if operation in ('poll_download','download_file'):
            self.attempts[operation]+=1
        self.used.add(row[0])
        if self.synthetic:
            return self.offline.request(method,url,**options)
        import requests
        if not self.observed and self.last_send is not None:
            self.context.delay(max(0,LIMITS['interval_seconds']-(time.monotonic()-self.last_send)))
            self.approval.validate(self.context)
        self.last_send=time.monotonic()
        session=requests.Session();session.trust_env=False
        session.mount('https://',requests.adapters.HTTPAdapter(max_retries=0))
        try:
            response=session.request('GET',url,headers=options['headers'],json=options.get('json'),
                                     stream=True,verify=True,allow_redirects=False,timeout=(10,20))
        except BaseException:
            session.close()
            raise
        close_response=response.close
        def close():
            try:close_response()
            finally:session.close()
        response.close=close
        return response

    def _operation(self, url, body):
        parsed=urlsplit(url)
        dataset_id=self.scope['dataset_id'] if self.collection else DATASET_ID
        base=f'https://api-open.data.gov.sg/v1/public/api/datasets/{dataset_id}'
        if url==f'https://api-production.data.gov.sg/v2/public/api/datasets/{dataset_id}/metadata' and body is None:
            return 'metadata'
        approved=collection_download_body(self.approval.selection) if self.collection else download_body(live_company_only=True)
        for path,operation in (('initiate-download','initiate_download'),('poll-download','poll_download')):
            if url==base+'/'+path and body==approved:
                return operation
        if parsed.scheme=='https' and body is None and self.issued_url==url:
            self.issued_url=None
            return 'download_file'
        raise WorkerError('authorization_scope')

    def accept_polled_url(self, url):
        self.issued_url=validate_download_url(url)
