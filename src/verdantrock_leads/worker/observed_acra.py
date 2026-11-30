"""Single-run ACRA C observed binding with fixture and attended transport admission."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
import sqlite3
from pathlib import Path
from random import uniform
from uuid import UUID

from ..b2b_sources.acra.adapter import rights_for
from ..b2b_sources.acra.batch import BatchStore, encoded
from ..b2b_sources.acra.collection_plan import CollectionExecutionScope, load_catalog
from ..b2b_sources.acra.content_screening import require_screened_rows
from ..b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from ..b2b_sources.acra.filtered_transport import DATASET_ID, FilteredDownloadClient, FilteredDownloadError
from ..b2b_sources.acra.observed_binding import (
    COLUMNS, MODE, CollectionObservedSnapshot, ObservedSnapshot, compare_observations, digest, observe,
)
from ..b2b_sources.acra.pilot_rights import CandidateObservationRights
from ..b2b_sources.acra.pinned_csv import CsvRejected, inspect_csv_structure, validate_rows
from ..response_diagnostics import ResponseFingerprint, ResponseRejection
from ..b2b_sources.acra.pinned_csv_evidence import read_observed_response, retain_response
from ..b2b_sources.acra.rights_revisions import RightsError
from ..b2b_sources.acra.version_binding import authorize_versions, reserve_version_call
from ..lead_collection.contracts import stable_id
from .acra_pilot import LIMITS, PILOT_CANDIDATE_DB, PILOT_PROTOCOL_DB
from .acra_quota import AcraCQuota
from .acra_retry import RETRYABLE_HTTP_STATUSES, RetryAfter, decide_retry
from .collection_live import LiveCollectionScope, MODE as LIVE_COLLECTION_MODE
from .contracts import TaskSpec, WorkerError
from .provider_accounting import RequestAuthority
from .runtime import ResultEnvelope
from .store import ROOT


BEFORE, DOWNLOAD, AFTER = 'observe_before', 'observed_download', 'observe_after'
CHILD_PREFIX = 'acra_batch_worker_observed_'
COLLECTION_MODE = 'acra_collection_observed_fixture_v1'


def register_fixture(adapter, service, pilot):
    protocol=adapter.store.path.resolve()
    if (protocol.name!=PILOT_PROTOCOL_DB or adapter.database.name!=PILOT_CANDIDATE_DB
            or protocol.is_relative_to((ROOT/'data').resolve())
            or adapter.database.parent!=protocol.parent or Path(service.path).parent!=protocol.parent
            or getattr(service.provider_registry,'adapter',None) is not adapter
            or pilot.worker_authority!=service.authority_id or not pilot.authorization_id.startswith('m2_fixture_')
            or not adapter.store.dataset(pilot.selection[0])['synthetic']):
        raise WorkerError('authorization_scope')
    if pilot.collection and pilot.collection.schema_profile.dataset not in load_catalog(adapter.config._root).datasets:
        raise WorkerError('authorization_scope')
    identity=pilot.execution_id
    binding=(CHILD_PREFIX+stable_id(pilot.mode,service.authority_id,identity),digest(pilot.scope()))
    with service.store.queue_write('dispatch') as con:
        run=con.execute('SELECT plan_id,scope_hash,authorization_id,occurrence_key,trigger_kind,status FROM worker_runs WHERE id=?',
                        (identity,)).fetchone()
        if not run or tuple(run)[:5]!=(pilot.plan_id,pilot.worker_scope,pilot.authorization_id,
                                        'manual:'+pilot.operation_id,'manual'):
            raise WorkerError('authorization_scope')
        prior=con.execute('SELECT child_authorization_id,binding_hash FROM worker_provider_runs WHERE run_id=?',
                          (identity,)).fetchone()
        if prior:
            if tuple(prior)!=binding:raise WorkerError('authorization_scope')
        elif run['status']=='queued':
            con.execute('INSERT INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                        (identity,*binding))
        else:
            raise WorkerError('unsafe_resume')


@dataclass(frozen=True)
class ObservedPilot:
    execution_id: str
    operation_id: str
    plan_id: str
    worker_authority: str
    worker_scope: str
    authorization_id: str
    rights_json: str
    expires_at: datetime
    rights_revision_id: str | None = None
    approved_owner_scope: str | None = None
    collection: CollectionExecutionScope | LiveCollectionScope | None = None
    trigger: str = 'manual'
    metadata_retry: bool = False

    def __post_init__(self):
        if self.metadata_retry and not isinstance(self.collection,LiveCollectionScope):
            raise WorkerError('authorization_scope')
        if self.trigger!='manual' and (self.trigger!='schedule' or not isinstance(self.collection,LiveCollectionScope)):
            raise WorkerError('authorization_scope')
        if isinstance(self.collection, LiveCollectionScope):
            if not self.live or not self.rights_revision_id:
                raise WorkerError('authorization_scope')
        elif self.collection and (self.live or self.rights_revision_id is not None):
            raise WorkerError('real_network_disabled')

    @property
    def mode(self):
        if self.live and self.collection:
            return LIVE_COLLECTION_MODE
        return COLLECTION_MODE if self.collection else MODE

    @property
    def selection(self):
        return self.collection.exact_selection if self.collection else ('C', DATASET_ID, 'primary', '23951')

    @property
    def maximum_records(self):
        return self.collection.maximum_records if self.collection else LIMITS['rows']

    @property
    def live(self):
        return self.approved_owner_scope is not None

    @property
    def seal(self):
        return self.approved_owner_scope or digest(self.scope())

    @classmethod
    def for_fixture(cls, service, run, operation_id, legacy, *, expires_at, collection=None):
        now = datetime.fromisoformat(run['created_at']) if collection else service.clock()
        grant = rights_for(legacy, DATASET_ID).model_copy(update=dict(reviewed_at=now, expires_at=expires_at,
            crm_storage='denied', csv_export='denied'))
        dataset_id = collection.schema_profile.dataset_id if collection else DATASET_ID
        if collection:
            grant = grant.model_copy(update={'dataset_id': dataset_id,
                                            'contract_reference': 'Synthetic collection fixture: ' + collection.rights_evidence})
        rights = CandidateObservationRights.model_validate(dict(grant=grant, source_fields=list(COLUMNS),
            purposes=['internal_research','lead_discovery','human_review']), context={'fixture_dataset': dataset_id})
        return cls(run['execution_id'], str(UUID(operation_id)), run['plan_id'], service.authority_id,
                   run['scope_hash'],run['authorization_id'],rights.model_dump_json(),expires_at,collection=collection)

    def scope(self):
        value = dict(mode=self.mode, synthetic=not self.live, execution_id=self.execution_id, operation_id=self.operation_id,
                    plan_id=self.plan_id, worker_authority=self.worker_authority, worker_scope=self.worker_scope,
                    authorization_id=self.authorization_id, rights_revision=self.rights_revision_id or digest(json.loads(self.rights_json)),
                    expires_at=self.expires_at.isoformat(), dataset_id=DATASET_ID, columns=list(COLUMNS),
                    filters=['23951','Local Company','Live Company'], limits=LIMITS,
                    candidate_storage='isolated_dev_local' if self.live else 'fixture_only')
        if self.collection:
            value.update(dataset_id=self.selection[1], columns=list(self.collection.wire_columns),
                         filters={COLUMNS[index]: expected for index,expected in self.collection.row_filters.items()},
                         limits={**LIMITS,'rows':self.maximum_records},
                         collection=self.collection.model_dump(mode='json'))
        return value | {'approved_owner_scope':self.approved_owner_scope} if self.live else value


class ObservedRequestAuthority(RequestAuthority):
    def __init__(self, execution, store, child):
        super().__init__(execution.context,store,child)
        self.execution = execution

    def check_phase(self, con, phase, operation):
        self.execution.check_scope()
        rows = con.execute('''SELECT c.operation, v.phase,c.diagnostic_json,c.status,c.http_status FROM calls c JOIN version_calls v
            ON c.id=v.call_id WHERE c.grant_id=? ORDER BY c.rowid''',(self.child_id,)).fetchall()
        retry=self.retryable_before(rows[0]) if rows else False
        steps = [(r['phase'],r['operation']) for r in rows[int(retry):]]
        initial = [(BEFORE,'metadata'),(DOWNLOAD,'initiate_download')]
        polls = [(DOWNLOAD,'poll_download')]
        ready = bool(rows and rows[-1]['diagnostic_json']=='{"poll":"ready"}')
        if phase == BEFORE:
            allowed = operation == 'metadata' and not steps and (not rows or self.execution.retrying_metadata)
        elif phase == DOWNLOAD:
            allowed = (operation == 'initiate_download' and steps==initial[:1]
                or operation == 'poll_download' and (steps==initial or steps==initial+polls and not ready)
                or operation == 'download_file' and ready and steps in (initial+polls,initial+polls*2))
        elif phase == AFTER:
            allowed = (operation == 'metadata' and len(steps) in (4,5)
                       and steps[-1]==(DOWNLOAD,'download_file') and self.execution.file_settled())
        else:
            allowed = False
        if not allowed:
            raise FilteredDownloadError('version_phase_scope')

    def retryable_before(self, call):
        return (self.execution.pilot.metadata_retry and call['operation']=='metadata' and call['phase']==BEFORE
                and call['status']=='api_http_error' and call['http_status'] in RETRYABLE_HTTP_STATUSES)

    def _durable(self, row, terminal=False):
        self.execution.check_scope()
        with self.store.connect() as con:
            call = con.execute('''SELECT c.*,v.phase FROM calls c JOIN version_calls v ON v.call_id=c.id
                WHERE c.id=? AND c.grant_id=?''',(row['acra_call_id'],self.child_id)).fetchone()
        if (not call or call['http_status'] is None or call['status']=='reserved'
                or row['http_status']!=call['http_status'] or row['response_bytes']!=call['response_bytes']):
            return False
        if call['status']!='ok':
            if self.retryable_before(call):
                return row['status']=='http_error' and bool(call['ended_at'])
            return terminal and (call['http_status'] in (401,403,429)
                or call['operation']=='download_file' and call['status'] in {'file_size_limit','invalid_content_length'})
        marker = json.loads(call['diagnostic_json'] or '{}')
        if call['operation']=='download_file':
            if terminal and marker.get('file_rejected') and 'raw_sha256' in marker:
                return True
            proof = self.execution.file_checkpoint()
            if not proof or proof['usage_id']!=row['usage_id'] or proof['call_id']!=row['acra_call_id']:
                return False
            # Re-open and authenticate the actual scoped ciphertext before acknowledgement.
            saved = self.execution.file_evidence(row)
            return saved == proof['evidence']
        if call['operation']=='metadata':
            saved = self.execution.metadata(call['phase'])
            return bool(saved and saved['call_id']==call['id'] and (terminal or 'rejected' not in saved['proof']))
        return marker.get('initiate')=='confirmed' if call['operation']=='initiate_download' else marker.get('poll') in {'waiting','ready'}


def read_receipt(store, identity):
    with store.connect() as con:
        row=con.execute('SELECT receipt_json FROM observed_c_snapshots WHERE execution_id=?',(identity,)).fetchone()
    return json.loads(row[0]) if row else None


class ObservedExecution:
    def __init__(self, adapter, context):
        from .acra_provider import OfflineAcraTransport
        from .acra_pilot import FilteredDownloadTransport

        self.adapter,self.context,self.pilot = adapter,context,adapter.observed_pilot
        self.collection = self.pilot.collection
        self.mode = self.pilot.mode
        self.shard, self.dataset_id, side, code = self.pilot.selection
        self.clock = context.service.clock
        self.identity = context.execution_id
        self.rights = CandidateObservationRights.model_validate_json(self.pilot.rights_json,
            context={'expected_dataset': self.dataset_id} if self.collection else None)
        self.rights_registry = adapter.observed_rights_registry
        self.scope = self.pilot.scope()
        self.owner_hash = self.pilot.seal
        self.store = BatchStore(adapter.store.path)
        self.child = CHILD_PREFIX+stable_id(self.mode,context.service.authority_id,self.identity)
        self.authority = ObservedRequestAuthority(self,self.store,self.child)
        daily=(self.collection.daily_requests if self.pilot.live else self.collection.fixture_daily_budget
               ) if self.collection else 6
        self.authority.quota = AcraCQuota(daily,metadata_retry=self.pilot.metadata_retry)
        self.store.request_authority = self.authority
        self.config = adapter.config.model_copy(update=dict(max_tasks=1,max_requests=6,max_polls_per_task=2,
            max_download_bytes=LIMITS['bytes'],max_records_per_task=self.pilot.maximum_records,min_interval_seconds=13))
        self.phase = BEFORE
        self.ticket = None
        self.retrying_metadata = False
        self.metadata_retried = False
        if self.pilot.live:
            if type(adapter.transport) is not FilteredDownloadTransport or not adapter.transport.observed:
                raise WorkerError('real_network_disabled')
            adapter.transport.bind(context)
            adapter.transport.observed_flow=self
        elif type(adapter.transport) is not OfflineAcraTransport:
            raise WorkerError('real_network_disabled')
        self.client = FilteredDownloadClient(reserve=self.reserve,finish=self.finish,session=adapter.transport,
            dataset_id=self.dataset_id,side=side,code=code,maximum_requests=6,
            columns=dict(zip(CANDIDATE_COLUMNS, self.collection.wire_columns, strict=True)) if self.collection else None,
            maximum_polls=2,maximum_bytes=LIMITS['bytes'],min_interval=13,sleeper=self.delay,live_company_only=True,
            fixture_collection=self.collection is not None and not self.pilot.live)

    def delay(self, seconds):
        if self.adapter.observed_delay:
            self.adapter.observed_delay(seconds)
        else:
            self.context.delay(seconds)
        self.check_scope()

    def check_scope(self):
        self.context.check()
        run=self.context.run
        spec=TaskSpec.model_validate(run['spec'])
        service=self.context.service
        select=spec.acra_selection
        protocol=self.store.path.resolve()
        if self.pilot.live:
            scope,_=self.adapter.transport.approval.validate(self.context)
            target_valid=(self.owner_hash==scope['owner_scope_sha256']
                          and self.adapter.observed_store_seal.value==scope['seal']
                          and self.store.path==self.adapter.observed_store_seal.protocol)
        else:
            target_valid=(self.pilot.authorization_id.startswith('m2_fixture_')
                          and not protocol.is_relative_to((ROOT/'data').resolve())
                          and Path(service.path).resolve().parent==protocol.parent)
        if (self.identity!=self.pilot.execution_id or run['plan_id']!=self.pilot.plan_id
                or run['authorization_id']!=self.pilot.authorization_id or run['scope_hash']!=self.pilot.worker_scope
                or not target_valid
                or self.pilot.worker_authority!=service.authority_id
                or run['occurrence_key']!=('daily:' if self.pilot.trigger=='schedule' else 'manual:')+self.pilot.operation_id
                or run['trigger_kind']!=self.pilot.trigger or spec.scope.providers!=['sg_acra']
                or not select or (select.shard,select.dataset_id,select.side,select.code)!=self.pilot.selection
                or spec.limits.max_cost_usd!=0 or spec.limits.max_bytes!=LIMITS['bytes']
                or spec.limits.max_records!=self.pilot.maximum_records or spec.limits.max_requests!=LIMITS['total_requests']
                or protocol.name!=PILOT_PROTOCOL_DB or self.adapter.database.name!=PILOT_CANDIDATE_DB
                or protocol.parent!=self.adapter.database.parent
                or bool(self.store.dataset(self.shard)['synthetic'])==self.pilot.live):
            raise WorkerError('authorization_scope')
        if self.clock()>=self.pilot.expires_at:
            raise WorkerError('authorization_expired')
        try:
            self.rights.require_current(self.clock())
            if self.rights_registry or self.pilot.rights_revision_id:
                from ..b2b_sources.acra.isolated_candidates import CandidateStore

                if not self.rights_registry or not self.pilot.rights_revision_id:
                    raise RightsError('source_rights')
                revision=self.rights_registry.require(self.pilot.rights_revision_id)
                binding=self.rights_registry.binding
                if (revision.rights!=self.rights or binding['candidate']!=str(self.adapter.database)
                        or binding['protocol']!=str(self.store.path) or binding['worker_authority']!=service.authority_id
                        or binding['candidate_authority']!=CandidateStore(self.adapter.database).installed()):
                    raise RightsError('source_rights')
        except ValueError:
            raise WorkerError('source_rights') from None

    def retention_deadlines(self, anchor):
        return self.rights_registry.require(self.pilot.rights_revision_id).deadlines(anchor) if self.rights_registry else None

    def prepare(self):
        run=self.context.run
        if self.pilot.live:
            from ..b2b_sources.acra.pinned_csv_evidence import CleanupRejected, maintain_directory

            self.adapter.observed_store_seal.validate()
            try:
                maintain_directory(self.store.path,execution_id=self.identity)
            except CleanupRejected as error:
                raise WorkerError(error.code) from None
        with self.context.service.store.queue_write('request') as con:
            self.context.service._checked(con,self.identity,self.context.token)
            existing = con.execute('SELECT child_authorization_id,binding_hash FROM worker_provider_runs WHERE run_id=?',
                                   (self.identity,)).fetchone()
            if not existing or tuple(existing)!=(self.child,self.owner_hash):
                raise WorkerError('authorization_scope')
        auth=authorize_versions(self.store,self.config,dict(kind='acra_versions_v1',authorization_id=self.child,
            execution_id=self.identity,actor='observed-worker' if self.pilot.live else 'synthetic-observed-worker',
            reference=('Observed C delegation; canonical spending is in Worker UsageLedger.' if self.pilot.live else
                       'Observed C synthetic delegation; canonical spending is in Worker UsageLedger.'),
            issued_at=run['created_at'],selections=[run['spec']['acra_selection']],maximum_requests=6,
            maximum_requests_per_task=6,maximum_polls_per_task=2,maximum_download_bytes=LIMITS['bytes'],
            maximum_records_per_task=self.pilot.maximum_records,ssic_version=self.config.ssic_version,
            rule_version=self.config.rule_version,entity_type='Local Company',active_only=True,live_company_only=True),
            synthetic=not self.pilot.live,pilot_bound=self.pilot.live)
        with self.store.connect(write=True) as con:
            row=con.execute('SELECT scope_json FROM observed_c_runs WHERE execution_id=?',(self.identity,)).fetchone()
            scope=encoded(self.scope)
            if row and row[0]!=scope:
                raise WorkerError('authorization_scope')
            if not row:
                if getattr(self.context,'resume_observed',False):
                    raise WorkerError('unsafe_resume')
                con.execute('INSERT INTO observed_c_runs VALUES(?,?,?)',(self.identity,auth.authorization_id,scope))

    def reserve(self, operation, _parameters):
        self.check_scope()
        ticket,delay=reserve_version_call(self.store,self.child,0,operation,phase=self.phase,config=self.config,clock=self.clock)
        self.ticket=ticket
        self.delay(max(delay,self.authority.cooldown(ticket)))
        if not self.pilot.live:
            self.authority.start(ticket)
        with self.store.connect(write=True) as con:
            scheduled=con.execute('SELECT started_at FROM calls WHERE id=?',(ticket,)).fetchone()[0]
            at=self.clock()
            if at<datetime.fromisoformat(scheduled):
                raise WorkerError('unsafe_resume')
            fencing=sha256(self.context.token.encode()).hexdigest()
            con.execute('UPDATE calls SET started_at=?,diagnostic_json=? WHERE id=?',
                        (at.isoformat(),encoded({'file_fence':fencing}) if operation=='download_file' else None,ticket))
        return ticket

    def finish(self, ticket, **values):
        with self.store.connect(write=True) as con:
            saved=con.execute('SELECT diagnostic_json FROM calls WHERE id=? AND grant_id=?',(ticket,self.child)).fetchone()
            diagnostic=json.loads(saved[0] or '{}') | (values['diagnostic'] or {})
            con.execute('UPDATE calls SET ended_at=?,status=?,http_status=?,response_bytes=?,elapsed_seconds=?,diagnostic_json=? WHERE id=?',
                (self.clock().isoformat(),values['status'],values['http_status'],values['response_bytes'],
                 values['elapsed_seconds'],encoded(diagnostic) if diagnostic else None,ticket))
        self.authority.finish(ticket,values)

    def mark(self, **marker):
        self.check_scope()
        with self.store.connect(write=True) as con:
            saved=con.execute('SELECT diagnostic_json FROM calls WHERE id=? AND grant_id=?',(self.ticket,self.child)).fetchone()
            if 'csv_structure' in marker or 'response_received' in marker:
                marker=json.loads(saved[0] or '{}') | marker
            con.execute('UPDATE calls SET diagnostic_json=? WHERE id=? AND grant_id=?',
                        (encoded(marker),self.ticket,self.child))

    def metadata(self, phase):
        self.check_scope()
        with self.store.connect() as con:
            row=con.execute('SELECT * FROM observed_c_metadata WHERE execution_id=? AND phase=?',(self.identity,phase)).fetchone()
        if not row:return None
        proof=json.loads(row['proof_json'])
        if proof.get('retain_until') and datetime.fromisoformat(proof['retain_until'])<=self.clock():
            raise WorkerError('unsafe_resume')
        if (proof.get('payload_retained',True) and sha256(row['raw']).hexdigest()!=proof['raw_metadata_sha256']
                or proof.get('payload_retained') is False and row['raw']):
            raise WorkerError('unsafe_resume')
        return dict(call_id=row['call_id'],proof=proof)

    def observe(self, phase):
        self.phase=phase
        try:
            raw=self.client.metadata_bytes(require_json=True)
        except FilteredDownloadError:
            if phase!=BEFORE or not self.pilot.metadata_retry or not self.ticket:
                raise
            with self.store.connect() as con:
                call=con.execute('''SELECT c.*,v.phase FROM calls c JOIN version_calls v ON v.call_id=c.id
                    WHERE c.id=? AND c.grant_id=?''',(self.ticket,self.child)).fetchone()
            if not call or not self.authority.retryable_before(call):
                raise
            diagnostic=json.loads(call['diagnostic_json'] or '{}')
            delay=decide_retry('metadata',outcome='confirmed_http',attempts=self.client.requests,
                remaining_attempts=1,remaining_seconds=(self.pilot.expires_at-self.clock()).total_seconds()-65,
                http_status=call['http_status'],retry_after=RetryAfter(diagnostic.get('retry_after_status','missing'),
                    diagnostic.get('retry_after_seconds'))).delay_seconds
            if delay is None:
                raise
            self.authority.settle()
            self.delay(delay+uniform(0,min(1,60-delay)))
            self.check_scope()
            self.client.stopped=False
            self.retrying_metadata=True
            try:
                raw=self.client.metadata_bytes(require_json=True)
                self.metadata_retried=True
            finally:
                self.retrying_metadata=False
        self.check_scope()
        horizons=self.retention_deadlines(self.clock())
        try:
            if self.collection and self.pilot.live:
                proof=observe(raw,dataset=self.collection.dataset)
            else:
                proof=observe(raw,profile=self.collection.schema_profile if self.collection else None)
        except (ValueError, UnicodeError, RecursionError, TypeError) as error:
            # Bound the diagnostic vocabulary, never put raw provider values in logs.
            reason=getattr(error,'code',str(error))
            reason=reason if reason.isascii() and reason.startswith('metadata_') and reason.isidentifier() else 'metadata_invalid'
            with self.store.connect(write=True) as con:
                con.execute('INSERT INTO observed_c_metadata VALUES(?,?,?,?,?,?)',
                    (self.identity,phase,self.ticket,b'',encoded(dict(raw_metadata_sha256=sha256(raw).hexdigest(),
                     rejected=reason,payload_retained=False)),self.clock().isoformat()))
            raise FilteredDownloadError(reason) from None
        safe={key:value for key,value in proof.items() if key not in {'fields'}}
        if horizons:
            safe['retain_until']=horizons['metadata'].isoformat()
        # Complete Schema and the nine-column mapping are kept in the bounded raw response.
        with self.store.connect(write=True) as con:
            con.execute('INSERT INTO observed_c_metadata VALUES(?,?,?,?,?,?)',
                        (self.identity,phase,self.ticket,raw,encoded(safe),self.clock().isoformat()))
            if phase==BEFORE:
                con.execute('''UPDATE version_selections SET initial_schema_json=?,initial_call_id=?,checked_at=?
                    WHERE authorization_id=? AND selection_index=0 AND initial_call_id IS NULL''',
                    (encoded({'binding_sha256':proof['release_observation_sha256']}),self.ticket,
                     self.clock().isoformat(),self.child))
        return safe

    def mapped(self):
        with self.context.service.store.connect() as con:
            calls=con.execute('SELECT * FROM worker_provider_calls WHERE run_id=? ORDER BY usage_id',(self.identity,)).fetchall()
            used=con.execute('SELECT id,operation,status FROM provider_usage WHERE run_id=? ORDER BY id',(self.identity,)).fetchall()
        with self.store.connect() as con:
            protocol=con.execute('SELECT id,operation,status,http_status FROM calls WHERE grant_id=? ORDER BY rowid',(self.child,)).fetchall()
        if (len(calls)!=len(used) or len(calls)!=len(protocol)
                or any(w['usage_id']!=u['id'] or w['acra_call_id']!=p['id'] or w['operation']!=p['operation']
                       or u['operation']!='acra_'+p['operation'] or w['child_authorization_id']!=self.child
                       for w,u,p in zip(calls,used,protocol))
                or any(w['http_status']!=p['http_status'] or w['status']!=u['status']
                       for w,u,p in zip(calls,used,protocol) if w['http_status'] is not None)):
            raise WorkerError('unsafe_resume')
        return calls

    def file_call(self):
        calls=[row for row in self.mapped() if row['operation']=='download_file']
        if len(calls)!=1 or calls[0]['http_status']!=200 or calls[0]['status']!='ok':
            raise WorkerError('unsafe_resume')
        return calls[0]

    def file_settled(self):
        return bool(self.file_checkpoint() and self.file_call()['acknowledged'])

    def file_checkpoint(self):
        with self.store.connect() as con:
            row=con.execute('SELECT proof_json FROM observed_c_files WHERE execution_id=?',(self.identity,)).fetchone()
        return json.loads(row[0]) if row else None

    def file_evidence(self, call):
        self.check_scope()
        try:
            content,proof=read_observed_response(self.store.path,self.identity,now=self.clock())
        except (OSError,ValueError):
            raise WorkerError('unsafe_resume') from None
        with self.store.connect() as con:
            metadata=con.execute('SELECT diagnostic_json FROM calls WHERE id=? AND grant_id=?',
                                 (call['acra_call_id'],self.child)).fetchone()
        recorded=json.loads((metadata and metadata[0]) or '{}')
        horizons=self.retention_deadlines(datetime.fromisoformat(proof['downloaded_at']))
        deadline=horizons['csv'] if horizons else self.pilot.expires_at
        if (proof['file_call_id']!=call['acra_call_id'] or proof['usage_id']!=call['usage_id']
                or proof['owner_scope_sha256']!=self.owner_hash or proof['worker_scope_sha256']!=self.pilot.worker_scope
                or proof['operation_id']!=self.pilot.operation_id or proof['plan_id']!=self.pilot.plan_id
                or proof['dataset_id']!=self.dataset_id or proof['file_bytes']!=call['response_bytes']
                or proof['body_sha256']!=sha256(content).hexdigest() or proof['http_status']!=200
                or proof['retention_until']!=deadline.isoformat()
                or not recorded.get('file_fence') or recorded['file_fence']!=proof['fencing_generation']):
            raise WorkerError('unsafe_resume')
        return proof

    def capture(self, raw, response):
        self.check_scope()
        with self.context.service.store.connect() as con:
            usage=con.execute('SELECT usage_id FROM worker_provider_calls WHERE acra_call_id=? AND run_id=?',
                              (self.ticket,self.identity)).fetchone()
        if not usage:raise WorkerError('unsafe_resume')
        before=self.metadata(BEFORE)['proof']
        received=ResponseFingerprint.from_body(execution_id=self.identity,usage_id=usage[0],format='csv',
            parser_version='acra_pinned_csv.v1',http_status=response['http_status'],
            content_type=response['content_type'],body=raw)
        self.mark(response_received=received.model_dump(mode='json'))
        structure=inspect_csv_structure(raw,COLUMNS,LIMITS['bytes'],self.pilot.maximum_records,
            wire_columns=self.collection.wire_columns if self.collection else None,
            media=response['content_type'],encoding=response['content_encoding'])
        sha=received.body_sha256
        diagnostic=dict(csv_structure=structure,raw_sha256=sha,file_bytes=len(raw))
        try:
            self.screen_csv(raw,response)
        except FilteredDownloadError as error:
            diagnostic['file_rejected']=error.code
            stage='content' if error.code.startswith('content_') else 'projection'
            diagnostic['response_rejection']=ResponseRejection(stage=stage,code=error.code).model_dump(mode='json')
            if isinstance(error,CsvRejected):
                diagnostic['rejection']={key:value for key,value in error.rejection.items() if key in
                    {'stage','line','field','actual_fields','expected_fields','value_shape','secondary_pair_missing','reason'}}
            self.mark(**diagnostic)
            raise
        self.mark(**diagnostic)
        # The evidence wrapper binds its manifest to the first observation, not the final snapshot.
        pre_id=stable_id(self.mode,'before',self.identity)
        received_at=self.clock()
        horizons=self.retention_deadlines(received_at)
        deadline=horizons['csv'] if horizons else self.pilot.expires_at
        self.check_scope()
        scope=dict(pinned_snapshot=dict(dataset_id=self.dataset_id,snapshot_id=pre_id,scope_sha256=self.owner_hash),
                   execution_id=self.identity,plan_id=self.pilot.plan_id,worker_scope_hash=self.pilot.worker_scope,
                   binding_sha256=before['release_observation_sha256'],retention_until=deadline.isoformat())
        retain_response(self.store.path,scope,self.rights,
            {**response,'downloaded_at':received_at.isoformat(),'operation_id':self.pilot.operation_id,
             'file_call_id':self.ticket,'usage_id':usage[0],'body_sha256':sha,
             'fencing_generation':sha256(self.context.token.encode()).hexdigest()},raw,clock=self.clock)

    def screen_csv(self, raw, proof):
        line_numbers=[]
        filters=self.collection.row_filters if self.collection else None
        rows=validate_rows(raw,list(COLUMNS),LIMITS['bytes'],self.pilot.maximum_records,
                           media=proof['content_type'],encoding=proof['content_encoding'],
                           allow_missing_secondary_markers=(
                               self.collection.schema_profile.allow_known_secondary_markers
                               if self.collection and not self.pilot.live else True),
                           line_numbers=line_numbers,filters=filters,
                           wire_columns=self.collection.wire_columns if self.collection else None)
        require_screened_rows(rows,ssic_rules=self.adapter.legacy.ssic.versions[self.config.ssic_version],
                              line_numbers=line_numbers,
                              fixed_values={COLUMNS[index]: value for index,value in filters.items()} if filters else None)
        return rows

    def checkpoint_file(self):
        self.check_scope()
        call=self.file_call()
        evidence=self.file_evidence(call)
        result=dict(call_id=call['acra_call_id'],usage_id=call['usage_id'],evidence=evidence,
                    projection_verified=True,integrity_verified=True)
        with self.store.connect(write=True) as con:
            old=con.execute('SELECT proof_json FROM observed_c_files WHERE execution_id=?',(self.identity,)).fetchone()
            if old and old[0]!=encoded(result):
                raise WorkerError('unsafe_resume')
            if not old:
                con.execute('INSERT INTO observed_c_files VALUES(?,?,?,?,?)',
                    (self.identity,call['acra_call_id'],call['usage_id'],encoded(result),self.clock().isoformat()))
        self.authority.settle()
        return result

    def complete(self, before, after, checkpoint):
        disposition=compare_observations(before,after)
        if disposition not in {'identical','serialization_only'}:
            raise FilteredDownloadError(disposition)
        self.check_scope()
        call=self.file_call()
        proof=self.file_evidence(call)
        if not call['acknowledged'] or proof!=checkpoint['evidence']:
            raise WorkerError('unsafe_resume')
        raw,_=read_observed_response(self.store.path,self.identity,now=self.clock())
        rows=self.screen_csv(raw,proof)
        model=CollectionObservedSnapshot if self.collection else ObservedSnapshot
        extra=dict(dataset_id=self.dataset_id,shard=self.shard,batch_id=self.collection.batch_id,
                   code=self.collection.code,side=self.collection.side) if self.collection else {}
        snapshot=model(snapshot_id=stable_id(self.mode,self.identity,call['acra_call_id']),
            official_dataset_version=before['dataset_version'],last_updated_at=before['timestamps']['lastUpdatedAt'],
            last_updated_utc=before['last_updated_utc'],metadata_before_sha256=before['raw_metadata_sha256'],
            metadata_after_sha256=after['raw_metadata_sha256'],release_observation_sha256=before['release_observation_sha256'],
            full_schema_sha256=before['full_source_schema_sha256'],projection_schema_sha256=before['projected_schema_sha256'],
            csv_sha256=proof['csv_sha256'],csv_size_bytes=proof['file_bytes'],downloaded_at=proof['downloaded_at'],
            row_count=len(rows),execution_id=self.identity,operation_id=self.pilot.operation_id,plan_id=self.pilot.plan_id,
            file_call_id=call['acra_call_id'],usage_id=call['usage_id'],owner_scope_sha256=self.owner_hash,
            worker_scope_sha256=self.pilot.worker_scope,rights_grant_revision=self.scope['rights_revision'],
            evidence_expiry_at=proof['retention_until'],**extra).model_dump(mode='json')
        usage=[r['usage_id'] for r in self.mapped()]
        binding=digest(dict(mode=self.mode,snapshot=snapshot,usage=usage))
        source=dict(snapshot_id=snapshot['snapshot_id'],binding_sha256=binding,execution_id=self.identity,
                    source_provider='sg_acra',dataset_id=self.dataset_id,attribution='ACRA / data.gov.sg',
                    license_url=self.rights.grant.license_url,usage_ids=usage,synthetic=not self.pilot.live)
        value=dict(snapshot={**snapshot,'binding_sha256':binding},source_receipt={**source,'receipt_id':digest(source)},
            comparison=disposition,candidate_contract=dict(accepted=True,committed=False,row_count=len(rows),
                candidate_destination='isolated_dev_local' if self.pilot.live else 'isolated_fixture_only',crm=False))
        self.persist_receipt(value)
        self.receive_candidates(value, raw, proof)
        return self.result('completed',count=len(rows))

    def receive_candidates(self, value, raw, proof):
        from ..b2b_sources.acra.isolated_candidates import CandidateError, CandidateStore

        try:
            registry=self.rights_registry
            if self.collection and self.pilot.live:
                from .collection_live import CollectionRightsAccess

                access=CollectionRightsAccess(self.adapter.transport.approval.registry)
                require=access.require
            else:
                require=(lambda revision:registry.require(revision).revision_id) if registry else None
            store=CandidateStore(self.adapter.database,clock=self.clock,
                observed_seal=self.adapter.observed_store_seal if self.pilot.live else None,
                require_revision=require)
            if not store.installed():
                with self.context.service.store.connect() as con:
                    intended=con.execute("SELECT 1 FROM worker_steps WHERE run_id=? AND step_key LIKE 'candidate-intent:%'",
                                         (self.identity,)).fetchone()
                if intended or self.pilot.live:raise WorkerError('unsafe_resume')
                return  # Existing .12 synthetic fixture with receipt-contract validation only.
            # Match the persisted SourceReceipt; no caller can replace the in-memory result.
            if read_receipt(self.store,self.identity)!=value:raise WorkerError('unsafe_resume')
            self.authority.settle()
            receipt=store.accept(self,value,raw,proof)
            if not receipt or not receipt['committed']:raise WorkerError('unsafe_resume')
        except (CandidateError,sqlite3.Error,OSError):
            raise WorkerError('unsafe_resume') from None

    def persist_receipt(self, value):
        self.check_scope()
        snapshot=value['snapshot']
        # Fence concurrent claims through the SQL commit. This is a lock order,
        # not a cross-database atomic transaction.
        service=self.context.service
        with self.store.connect(write=True) as con:
            with service.store.queue_write('checkpoint') as worker:
                service._checked(worker,self.identity,self.context.token)
                old=con.execute('SELECT receipt_json FROM observed_c_snapshots WHERE execution_id=?',(self.identity,)).fetchone()
                raw=encoded(value)
                if old and old[0]!=raw:raise WorkerError('operation_conflict')
                if not old:
                    con.execute('INSERT INTO observed_c_snapshots VALUES(?,?,?,?,?)',
                                (self.identity,snapshot['file_call_id'],snapshot['snapshot_id'],snapshot['binding_sha256'],raw))
                service._checked(worker,self.identity,self.context.token)
                con.commit()

    def result(self, state, *, count=0, error=None):
        value=ResultEnvelope(state,count,synthetic=not self.pilot.live,error_code=error)
        self.authority.commit_result(value.__dict__,count)
        return value

    def execute(self):
        self.check_scope()
        self.prepare()
        try:
            if getattr(self.context,'resume_observed',False):
                before=self.metadata(BEFORE)
                old=self.mapped()
                if not before or not old or old[-1]['operation'] not in {'download_file','metadata'}:
                    raise WorkerError('unsafe_resume')
                checkpoint=self.checkpoint_file()
                after=self.metadata(AFTER)
                if old[-1]['operation']=='metadata' and not after:
                    raise WorkerError('unsafe_resume')
                if 'rejected' in before['proof'] or after and 'rejected' in after['proof']:
                    raise WorkerError('unsafe_resume')
                last=after['proof'] if after else self.observe(AFTER)
                return self.complete(before['proof'],last,checkpoint)
            if self.mapped():
                raise WorkerError('unsafe_resume')
            before=self.observe(BEFORE)
            self.phase=DOWNLOAD
            self.client.initiate()
            self.mark(initiate='confirmed')
            url=None
            for _ in range(LIMITS['polls']-int(self.metadata_retried)):
                url=self.client.poll()
                self.mark(poll='ready' if url else 'waiting')
                if url:break
            if not url:return self.result('waiting',error='waiting')
            self.client.download(url,capture=self.capture)
            checkpoint=self.checkpoint_file()
            after=self.observe(AFTER)
            return self.complete(before,after,checkpoint)
        except FilteredDownloadError as error:
            with self.store.connect(write=True) as con:
                con.execute("UPDATE version_batches SET phase='failed',error_code=? WHERE authorization_id=?",
                            (error.code,self.child))
            self.authority.settle(terminal=True)
            return self.result('blocked',error=error.code)
