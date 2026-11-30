"""One authority: existing provider_runs + UsageLedger, no new tables or DBs.

Byte holds and canonical request reservation commit in ONE SQLite transaction.
Uncertain requests keep their maximum credit and cannot be automatically replayed.
"""
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import sqlite3
from uuid import uuid4,uuid5,NAMESPACE_URL

from pydantic import Field

from ...b2b_sources.models import SafeModel
from ...lead_collection.contracts import fingerprint
from ...lead_collection.trial_preparation import BBOX
from ...providers import PLACE_DISCOVERY_COLUMNS
from ...response_diagnostics import ResponseFingerprint, ResponseRejection
from ..usage import UsageLedger,timestamp
from ..config import Limits
from ..types import ProviderError
from . import TrialError

ROOT=Path(__file__).resolve().parents[4]
CAMPAIGN_ID=str(uuid5(NAMESPACE_URL,'verdantrock:m1.3.1:sg_west_tile8:overture'))


class Caps(SafeModel):
    max_requests:int=Field(default=24,ge=1,le=24)
    max_bytes:int=Field(default=32*1024**2,ge=1,le=32*1024**2)
    max_response_bytes:int=Field(default=8*1024**2,ge=1,le=8*1024**2)
    max_decoded_bytes:int=Field(default=16*1024**2,ge=1,le=16*1024**2)
    max_scanned:int=Field(default=5000,ge=1,le=5000)
    max_places:int=Field(default=100,ge=1,le=100)
    max_sample_bytes:int=Field(default=1024**2,ge=1,le=1024**2)


class Approval(SafeModel):
    task: str = 'm1_3_1'
    authorization_id:str=Field(pattern=r'^m1_3_1_[a-f0-9-]{36}$')
    actor:str=Field(min_length=1,max_length=100)
    reference:str=Field(min_length=10,max_length=1000)
    approved_at:datetime
    expires_at:datetime
    scope_hash:str
    allow_canonical_audit_writes:bool=False
    approve_http_entity_body_metric:bool=False
    daily_http_limit:int=Field(default=5,ge=1,le=24)
    approve_daily_http_limit_override:bool=False
    synthetic:bool=False


class Campaign:
    campaign_id=CAMPAIGN_ID
    approval_model=Approval
    caps_model=Caps
    task_name='m1_3_1'
    discovery_checkpoint='waiting_admission'

    def __init__(self,path):
        self.run_id=self.campaign_id
        self.ledger=UsageLedger(Path(path).resolve(),initialize=False)
        params=self.parameters()
        if params.get('authority_path')!=str(self.ledger.path):raise TrialError('authority_mismatch')
        self.caps=self.caps_model.model_validate(params['caps'])
        self.approval=self.approval_model.model_validate(params['approval'])

    @staticmethod
    def scope_hash():
        from ...rules import rule_hash
        from ...config import load_config
        from .http import STAC,DOC_URLS,ORIGIN
        return fingerprint(dict(campaign='m1_3_1',country='SG',region='sg_west_tile8',bbox=BBOX,
            provider='overture',dataset='theme=places/type=place',columns=PLACE_DISCOVERY_COLUMNS,
            industries=['ready_mix_concrete','precast_concrete','concrete_products','cement'],
            rules_hash=rule_hash(load_config(ROOT/'config')),
            endpoints=[STAC,*DOC_URLS,ORIGIN],
            caps=Caps().model_dump(),purposes=['place_discovery','industry_review','relationship_suggestions'],
            byte_metric='http_entity_body_bytes',automatic_retries=0,redirects=False))

    @classmethod
    def prepare(cls,path,approval,*,caps=None,daily_limit=None):
        approval=cls.approval_model.model_validate(approval.model_dump());caps=caps or cls.caps_model()
        cls.check_approval(approval)
        daily_limit=approval.daily_http_limit if daily_limit is None else daily_limit
        path=Path(path).resolve()
        if not path.is_file():raise TrialError('configuration_error')
        if not approval.synthetic and path!=(ROOT/'data/leads.sqlite3').resolve():
            raise TrialError('authority_mismatch')
        if not approval.synthetic and (caps!=cls.caps_model() or daily_limit!=approval.daily_http_limit):raise TrialError('scope_changed')
        parameters=dict(authority_path=str(path),approval=approval.model_dump(mode='json'),caps=caps.model_dump(),
            daily_limit=daily_limit,execution_id=str(uuid4()),scope_hash=cls.scope_hash())
        state=dict(bytes_received=0,byte_charge=0,pending=None,calls=[],phase='prepared',
            decoded_bytes=0,scanned=0,places=0)
        with sqlite3.connect(path,timeout=30) as con:
            con.execute('BEGIN IMMEDIATE')
            if con.execute('SELECT 1 FROM provider_runs WHERE id=?',(cls.campaign_id,)).fetchone():
                raise TrialError('campaign_exists')
            cls.validate_initialization(con,parameters)
            con.execute('INSERT INTO provider_runs VALUES (?,?,?,?,?,?,?,?)',
                (cls.campaign_id,'overture',timestamp(),None,'prepared',json.dumps(parameters),json.dumps(state),None))
        return cls(path)

    @classmethod
    def validate_initialization(cls,con,parameters):
        """Trusted campaign-specific binding in the same registration transaction."""

    @classmethod
    def check_approval(cls,approval):
        now=datetime.now(timezone.utc)
        if (approval.task!=cls.task_name or approval.scope_hash!=cls.scope_hash()
            or not approval.allow_canonical_audit_writes):raise TrialError('approval_required')
        if not approval.approved_at<=now<approval.expires_at:raise TrialError('approval_expired')
        if approval.expires_at-approval.approved_at>timedelta(days=7):raise TrialError('approval_expired')
        if not approval.approve_http_entity_body_metric:raise TrialError('byte_metric_unapproved')
        if approval.daily_http_limit>5 and not approval.approve_daily_http_limit_override:
            raise TrialError('approval_required')

    def parameters(self):
        with self.ledger.connect() as con:
            row=con.execute('SELECT parameters_json FROM provider_runs WHERE id=?',(self.run_id,)).fetchone()
        if row is None:raise TrialError('source_not_ready')
        return json.loads(row[0])

    def snapshot(self):
        with self.ledger.connect() as con:
            status,raw=con.execute('SELECT status,statistics_json FROM provider_runs WHERE id=?',(self.run_id,)).fetchone()
            count=con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(self.run_id,)).fetchone()[0]
        state=json.loads(raw)
        return dict(status=status,state=state,requests=count,needs_reconciliation=bool(state['pending']) or
            status=='needs_reconciliation',authorization_id=self.approval.authorization_id,
            execution_id=self.parameters()['execution_id'],synthetic=self.approval.synthetic,
            byte_metric='http_entity_body_bytes_excludes_headers_tls_tcp')

    def change(self,callback):
        with self.ledger.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            status,raw=con.execute('SELECT status,statistics_json FROM provider_runs WHERE id=?',(self.run_id,)).fetchone()
            state=json.loads(raw);new_status=callback(con,status,state) or status
            con.execute('UPDATE provider_runs SET statistics_json=?,status=? WHERE id=?',
                (json.dumps(state),new_status,self.run_id))

    def claim(self,phase):
        self.check_approval(self.approval)
        def update(con,status,state):
            if state['pending']:raise TrialError('needs_reconciliation')
            if status!=phase:raise TrialError('execution_claimed')
            state['phase']=phase
            return 'running'
        self.change(update)

    def checkpoint(self,status,**values):
        def update(con,old,state):
            if state['pending']:raise TrialError('needs_reconciliation')
            state.update(values);return status
        self.change(update)

    def validate_reservation(self,operation,state,*,requested_range=None,url_key=None):
        """Optional phase ceilings, checked inside the ORIGINAL reserve txn."""

    def reserve(self,operation,*,url_key,requested_range=None):
        request_id=str(uuid4())
        def guard(con,provider,run,op,cost):
            self.check_approval(self.approval)
            status,raw=con.execute('SELECT status,statistics_json FROM provider_runs WHERE id=?',(self.run_id,)).fetchone()
            state=json.loads(raw)
            if state['pending']:raise TrialError('needs_reconciliation')
            if status!='running':raise TrialError('phase_conflict')
            if len(state['calls'])>=self.caps.max_requests:raise TrialError('request_limit')
            self.validate_reservation(operation,state,requested_range=requested_range,url_key=url_key)
            credit=min(self.caps.max_response_bytes,self.caps.max_bytes-state['byte_charge'])
            if credit<=0:raise TrialError('byte_limit')
            state['byte_charge']+=credit;state['pending']=request_id
            state['calls'].append(dict(request_id=request_id,operation=operation,url_key=url_key,
                requested_range=requested_range,credit=credit,received=0,status='reserved',http_status=None,
                started_at=timestamp()))
            con.execute('UPDATE provider_runs SET statistics_json=? WHERE id=?',(json.dumps(state),self.run_id))
        def recorder(con,ticket):
            raw=con.execute('SELECT statistics_json FROM provider_runs WHERE id=?',(self.run_id,)).fetchone()[0]
            state=json.loads(raw);state['calls'][-1]['usage_id']=ticket
            con.execute('UPDATE provider_runs SET statistics_json=? WHERE id=?',(json.dumps(state),self.run_id))
        ledger=UsageLedger(self.ledger.path,initialize=False,reservation_guard=guard,reservation_recorder=recorder)
        limits=Limits(max_requests_per_run=self.caps.max_requests,
            max_requests_per_day=self.parameters()['daily_limit'],monthly_budget_usd=0,retries=0,
            min_interval_seconds=0 if self.approval.synthetic else 2)
        try:ticket=ledger.reserve('overture',self.run_id,operation,'controlled_http',0,limits)
        except ProviderError as exc:raise TrialError('request_limit' if exc.code=='run_quota' else exc.code) from None
        return request_id,ticket

    def record(self,request_id,*,received=0,http_status=None,complete=False,error=None,uncertain=False,
               fingerprint:ResponseFingerprint|None=None,rejection:ResponseRejection|None=None):
        def update(con,status,state):
            if state['pending']!=request_id:raise TrialError('needs_reconciliation')
            call=state['calls'][-1]
            if received<0 or call['received']+received>call['credit']:raise TrialError('byte_limit')
            call['received']+=received;state['bytes_received']+=received
            if http_status is not None:call['http_status']=http_status
            if fingerprint is not None:
                if (not (complete or error) or fingerprint.usage_id!=call['usage_id']
                    or fingerprint.execution_id!=self.run_id or fingerprint.http_status!=call['http_status']
                    or fingerprint.body_bytes!=call['received'] or 'response_fingerprint' in call):
                    raise TrialError('response_format')
                call['response_fingerprint']=fingerprint.model_dump(mode='json')
            if rejection is not None:
                call['response_rejection']=rejection.model_dump(mode='json')
            if complete:
                state['byte_charge']-=call['credit']-call['received'];state['pending']=None
                call['status']='ok';call['finished_at']=timestamp()
                con.execute("UPDATE provider_usage SET status='ok' WHERE id=?",(call['usage_id'],))
            if error:
                call['status']='needs_reconciliation' if uncertain else error;call['finished_at']=timestamp()
                state['last_error']='needs_reconciliation' if uncertain else error
                if not uncertain:state['pending']=None
                # Keep the entire byte hold after failure: unread/uncertain bytes are not a refund.
                con.execute("UPDATE provider_usage SET status=? WHERE id=?",
                    ('network_error' if uncertain else 'http_error',call['usage_id']))
                return 'needs_reconciliation' if uncertain else 'failed'
        self.change(update)
