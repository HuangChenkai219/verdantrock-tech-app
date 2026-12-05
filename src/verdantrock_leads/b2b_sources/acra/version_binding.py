"""One-time current-version discovery inside an immutable business authorization.

Both phases use the SAME grants/calls ledger. A locked v1 execution view is
derived from verified metadata; no issued grant or historical job is rewritten.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import json
import time
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import Field

from ..models import SafeModel
from ...lead_collection.contracts import stable_id
from .batch import encoded, signature, now, rules, hash_task_scope
from .batch_planning import plan_selected
from .filtered_download import CANDIDATE_COLUMNS, DATASET_ID
from .filtered_transport import FilteredDownloadClient, FilteredDownloadError, download_body


class FixedSelection(SafeModel):
    shard: str = Field(pattern=r'^(?:[A-Z]|Others)$')
    dataset_id: str = Field(pattern=r'^d_[a-f0-9]{32}$')
    side: Literal['primary', 'secondary']
    code: str = Field(pattern=r'^\d{5}$')


class VersionAuthorization(SafeModel):
    kind: Literal['acra_versions_v1']
    authorization_id: str = Field(pattern=r'^acra_batch_[a-zA-Z0-9_-]{5,80}$')
    execution_id: str = Field(pattern=r'^[a-f0-9-]{36}$')
    actor: str = Field(min_length=1, max_length=120)
    reference: str = Field(min_length=15, max_length=1000)
    issued_at: datetime
    selections: list[FixedSelection] = Field(min_length=1, max_length=100)
    maximum_requests: int = Field(ge=1, le=600)
    maximum_requests_per_task: int = Field(ge=1, le=6)
    maximum_polls_per_task: int = Field(ge=0, le=2)
    maximum_download_bytes: int = Field(ge=1024, le=2097152)
    maximum_records_per_task: int = Field(ge=1, le=5000)
    ssic_version: Literal['2020', '2025']
    rule_version: str
    entity_type: Literal['Local Company']
    active_only: Literal[True]
    live_company_only: bool = False

    @property
    def metadata_only(self) -> bool:
        return self.maximum_polls_per_task == 0


def fixed_hash(auth: VersionAuthorization) -> str:
    value = auth.model_dump(mode='json', exclude={'authorization_id', 'execution_id', 'actor', 'reference', 'issued_at'})
    value['columns'] = CANDIDATE_COLUMNS
    if not auth.live_company_only:
        value.pop('live_company_only')
    return signature(value)


def binding_entry(store, identity):
    """Absent on older sidecars: the v1 protocol keeps its existing behavior."""
    with store.connect() as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='version_batches'").fetchone():
            return None
        row = c.execute('SELECT * FROM version_batches WHERE authorization_id=?', (identity,)).fetchone()
    return dict(row) if row else None


def authorize_versions(store, config, authorization, *, synthetic=False, pilot_bound=False, pinned=False):
    try:
        auth = VersionAuthorization.model_validate(authorization)
    except (ValueError, TypeError):
        raise ValueError('invalid_version_authorization') from None
    choices = [(s.shard, s.dataset_id, s.side, s.code) for s in auth.selections]
    observed_mode = auth.authorization_id.startswith('acra_batch_worker_observed_')
    observed = observed_mode and not synthetic
    fixture_collection = None
    if observed_mode and synthetic:
        from ...worker.observed_acra import ObservedRequestAuthority

        authority = getattr(store, 'request_authority', None)
        if type(authority) is ObservedRequestAuthority and authority.child_id == auth.authorization_id:
            fixture_collection = authority.execution.collection
    if observed:
        from ...worker.observed_acra import ObservedRequestAuthority

        authority=getattr(store,'request_authority',None)
        if (type(authority) is not ObservedRequestAuthority or not authority.execution.pilot.live
                or authority.child_id!=auth.authorization_id or not pilot_bound or not auth.live_company_only
                or auth.metadata_only or pinned or (auth.maximum_requests,auth.maximum_requests_per_task)!= (6,6)):
            raise ValueError('fixed_c_pilot_scope')
    if auth.metadata_only and (not auth.live_company_only or not pilot_bound or synthetic
            or not auth.authorization_id.startswith('acra_batch_metadata_')
            or auth.maximum_requests != 1 or auth.maximum_requests_per_task != 1):
        raise ValueError('metadata_only_authorization_scope')
    if pinned and (not pilot_bound or not auth.live_company_only or not auth.authorization_id.startswith('acra_batch_worker_')
                   or auth.maximum_requests!=5 or auth.maximum_requests_per_task!=5):
        raise ValueError('pinned_download_authorization_scope')
    collection = authority.execution.collection if observed else fixture_collection
    expected_choices = [collection.exact_selection] if collection else [('C',DATASET_ID,'primary','23951')]
    if auth.live_company_only and (not (synthetic or pilot_bound) or choices != expected_choices
            or auth.maximum_requests>7 or auth.maximum_records_per_task>20 or config.min_interval_seconds<13):
        raise ValueError('fixed_c_pilot_scope')
    if (auth.issued_at.tzinfo is None or len(set(choices)) != len(choices)
        or len({s.dataset_id for s in auth.selections}) != len(choices)
        or len(choices) > config.max_tasks or auth.maximum_requests > config.max_requests
        or auth.maximum_polls_per_task > config.max_polls_per_task
        or auth.maximum_download_bytes != config.max_download_bytes
        or auth.maximum_records_per_task != config.max_records_per_task
        or auth.rule_version != config.rule_version or auth.ssic_version != config.ssic_version):
        raise ValueError('fixed_authorization_scope')
    if synthetic and store.path.resolve() == Path(config.database).resolve():
        raise ValueError('synthetic_formal_database_forbidden')
    for selection in auth.selections:
        dataset = store.dataset(selection.shard)
        origin = 'official_page' if auth.metadata_only or pinned or observed else 'official_api'
        if (dataset['dataset_id'] != selection.dataset_id or dataset['origin'] != origin
            or dataset['status'] in {'retired', 'not_in_latest_catalog'}
            or (dataset['synthetic'] and not synthetic)
            or (fixture_collection is None and selection.code not in rules(config, auth.ssic_version))
            or (fixture_collection is not None and not dataset['synthetic'])):
            raise ValueError('fixed_catalog_scope')
    raw = encoded(auth.model_dump(mode='json',exclude=set() if auth.live_company_only else {'live_company_only'})); business_hash = fixed_hash(auth)
    with store.connect(write=True) as c:
        old = c.execute('SELECT * FROM version_batches WHERE authorization_id=?', (auth.authorization_id,)).fetchone()
        if old:
            if old['authorization_json'] != raw or old['synthetic'] != int(synthetic) or old['fixed_hash'] != business_hash:
                raise ValueError('version_authorization_conflict')
            return auth
        if c.execute('SELECT 1 FROM grants WHERE id=?', (auth.authorization_id,)).fetchone():
            raise ValueError('version_authorization_conflict')
        c.execute('INSERT INTO grants VALUES(?,?,?,?,?,?,?,?)', (auth.authorization_id, business_hash,
            encoded(choices), auth.maximum_requests, auth.maximum_polls_per_task,
            auth.issued_at.isoformat(), auth.actor, auth.reference))
        c.execute('INSERT INTO version_batches(authorization_id,execution_id,fixed_hash,authorization_json,synthetic,phase) VALUES(?,?,?,?,?,?)',
            (auth.authorization_id, auth.execution_id, business_hash, raw, int(synthetic), 'authorized'))
        for index, selection in enumerate(auth.selections):
            c.execute('INSERT INTO version_selections(authorization_id,selection_index,fixed_json) VALUES(?,?,?)',
                (auth.authorization_id, index, encoded(selection.model_dump())))
    return auth


def validate_execution_view(entry, grant):
    auth = VersionAuthorization.model_validate_json(entry['authorization_json'])
    if auth.metadata_only:raise ValueError('metadata_only_authorization_scope')
    plan = json.loads(entry['plan_json']) if entry['plan_json'] else None
    if (entry['phase'] not in {'locked', 'running', 'waiting'} or not plan
        or grant.scope_hash != entry['locked_hash']
        or grant.task_ids != [t['id'] for t in plan['tasks']]
        or grant.maximum_requests != auth.maximum_requests
        or grant.maximum_polls_per_task != auth.maximum_polls_per_task
        or grant.include_discovery or grant.actor != auth.actor or grant.reference != auth.reference
        or grant.issued_at != auth.issued_at):
        raise ValueError('version_binding_scope')


def reserve_version_call(store, identity, index, operation, *, phase, config, job_id=None, token=None, clock=None):
    """Atomic reservation, including discovery, and per-selection operation caps."""
    delegated=identity.startswith(('acra_batch_worker_','acra_batch_metadata_'))
    authority=getattr(store,'request_authority',None) if delegated else None
    if delegated and authority is None:
        raise FilteredDownloadError('worker_authority_required')
    with store.connect(write=True) as c:
        entry = c.execute('SELECT * FROM version_batches WHERE authorization_id=?', (identity,)).fetchone()
        auth = VersionAuthorization.model_validate_json(entry['authorization_json'])
        if auth.metadata_only and (phase!='discover' or operation!='metadata' or job_id is not None):
            raise FilteredDownloadError('fixed_operation_scope')
        selection = c.execute('SELECT * FROM version_selections WHERE authorization_id=? AND selection_index=?', (identity,index)).fetchone()
        if not selection or operation not in {'metadata','initiate_download','poll_download','download_file'}:
            raise FilteredDownloadError('fixed_operation_scope')
        if phase not in {'discover', 'execute'}:
            from ...worker.observed_acra import ObservedRequestAuthority
            if (type(authority) is not ObservedRequestAuthority or job_id is not None
                    or bool(entry['synthetic'])==authority.execution.pilot.live):
                raise FilteredDownloadError('version_phase_scope')
            authority.check_phase(c, phase, operation)
        if (phase == 'discover' and (entry['phase'] != 'discovering' or operation != 'metadata')
            or phase == 'execute' and (entry['phase'] not in {'locked','running','waiting'} or selection['job_id'] != job_id)):
            raise FilteredDownloadError('version_phase_scope')
        if job_id:
            owner = c.execute('SELECT lease_token FROM jobs WHERE id=?',(job_id,)).fetchone()
            if not owner or owner[0] != token: raise FilteredDownloadError('job_lease_lost')
        rows = c.execute('SELECT c.*,v.selection_index,v.phase FROM calls c JOIN version_calls v ON c.id=v.call_id WHERE c.grant_id=?',(identity,)).fetchall()
        # Count all root calls, including an uncertain reservation, not just 200s.
        if c.execute('SELECT count(*) FROM calls WHERE grant_id=?',(identity,)).fetchone()[0] >= auth.maximum_requests:
            raise FilteredDownloadError('grant_request_limit')
        selected = [r for r in rows if r['selection_index']==index]
        if len(selected) >= auth.maximum_requests_per_task: raise FilteredDownloadError('task_request_limit')
        same = [r for r in selected if r['operation']==operation]
        if operation == 'poll_download' and (len(same)>=auth.maximum_polls_per_task
                or sum(r['operation']=='poll_download' for r in rows)>=len(auth.selections)*auth.maximum_polls_per_task):
            raise FilteredDownloadError('grant_poll_limit')
        if operation == 'metadata' and any(r['phase']==phase for r in same) and not (
                phase=='observe_before' and len(rows)==1 and authority.retryable_before(rows[0])):
            raise FilteredDownloadError('metadata_already_attempted')
        if operation in {'initiate_download','download_file'} and same:
            raise FilteredDownloadError('operation_already_attempted')
        last = c.execute('SELECT max(started_at) FROM calls').fetchone()[0]
        current = clock() if clock is not None else datetime.now(timezone.utc)
        scheduled = max(current,datetime.fromisoformat(last)+timedelta(seconds=config.min_interval_seconds)) if last else current
        ticket = str(uuid4())
        if authority is not None:
            authority.reserve(identity,ticket,operation)
        c.execute('INSERT INTO calls(id,grant_id,job_id,operation,started_at,status) VALUES(?,?,?,?,?,?)',
                  (ticket,identity,job_id,operation,scheduled.isoformat(),'reserved'))
        c.execute('INSERT INTO version_calls VALUES(?,?,?,?)',(ticket,identity,index,phase))
    if authority is not None:authority.registered(ticket)
    return ticket, max(0,(scheduled-current).total_seconds())


def selection_index(store, identity, job_id):
    with store.connect() as c:
        row=c.execute('SELECT selection_index FROM version_selections WHERE authorization_id=? AND job_id=?',(identity,job_id)).fetchone()
    if not row:raise ValueError('bound_job_not_found')
    return row[0]


def initial_schema(store, identity, job_id, *, pinned_scope=None):
    with store.connect() as c:
        if pinned_scope:
            saved=c.execute('SELECT initial_schema_json FROM version_selections WHERE authorization_id=? AND job_id=? AND initial_call_id IS NULL',
                            (identity,job_id)).fetchone()
            if saved and saved[0]:
                schema=json.loads(saved[0]); snapshot=pinned_scope['pinned_snapshot']
                if (schema['snapshot_id']==snapshot['snapshot_id'] and schema['binding_sha256']==pinned_scope['binding_sha256']
                        and schema['prior_metadata_call_id']==pinned_scope['prior_call_id']):return schema
            raise FilteredDownloadError('unverified_version_snapshot')
        row=c.execute('''SELECT s.*,c.status,c.http_status FROM version_selections s
            JOIN calls c ON s.initial_call_id=c.id WHERE s.authorization_id=? AND s.job_id=?''',(identity,job_id)).fetchone()
    if not row or row['status']!='ok' or row['http_status']!=200 or not row['initial_schema_json']:
        raise FilteredDownloadError('unverified_version_snapshot')
    return json.loads(row['initial_schema_json'])


def record_recheck(store, identity, job_id, schema):
    with store.connect(write=True) as c:
        c.execute('UPDATE version_selections SET recheck_schema_json=? WHERE authorization_id=? AND job_id=?',
                  (encoded(schema),identity,job_id))


def bind_versions(store, config, auth, *, pinned=False, successor_execution=None):
    """One lock per issued business scope. Deterministic planner IDs are reused."""
    if auth.metadata_only:raise ValueError('metadata_only_authorization_scope')
    entry = binding_entry(store,auth.authorization_id)
    if entry['locked_hash']:raise ValueError('versions_already_locked')
    with store.connect() as c:
        snapshots=[dict(r) for r in c.execute('SELECT * FROM version_selections WHERE authorization_id=? ORDER BY selection_index',(auth.authorization_id,))]
    if len(snapshots)!=len(auth.selections) or any(not r['initial_schema_json'] for r in snapshots):
        raise ValueError('version_discovery_incomplete')
    schemas={s.dataset_id:json.loads(row['initial_schema_json']) for s,row in zip(auth.selections,snapshots,strict=True)}

    class SnapshotView:
        def jobs(self):return [] if successor_execution else store.jobs()
        def dataset(self,shard):
            d=store.dataset(shard); schema=schemas[d['dataset_id']]
            return {**d,'source_version':schema['source_version'],'schema_json':encoded(schema),
                    'enabled':1 if pinned else d['enabled']}

    plan=plan_selected(SnapshotView(),config,selections=[f'{s.shard}:{s.side}:{s.code}' for s in auth.selections],
                       max_tasks=len(auth.selections),request_budget=auth.maximum_requests)
    for task,s in zip(plan['tasks'],auth.selections,strict=True):
        schema=schemas[s.dataset_id]
        if schema['columns']!=CANDIDATE_COLUMNS:raise FilteredDownloadError('metadata_column_name_conflict')
        if any(v=='boolean' for v in schema['data_types'].values()):raise FilteredDownloadError('metadata_type_incompatible')
        task['columns']=schema['columns']
        task['body']=download_body(side=s.side,code=s.code,columns=task['columns'],live_company_only=auth.live_company_only)
        if successor_execution:
            # The separately approved one-shot run gets a new protocol job even
            # when the official release timestamp matches the rejected trial.
            task['scope_key']=signature([task['scope_key'],successor_execution])
            task['id']=stable_id('acra',task['scope_key'])
    plan['scope_hash']=hash_task_scope(plan['tasks'])
    # No edits to previous planned/failed jobs. Such a collision needs a separate
    # recovery decision rather than an invented ID or reset of historical state.
    old={j['id']:j for j in store.jobs()}
    if any(t['id'] in old and old[t['id']]['status'] not in {'completed','partial','skip_unchanged'} for t in plan['tasks']):
        raise ValueError('historical_job_preserved')
    with store.connect(write=True) as c:
        row=c.execute('SELECT * FROM version_batches WHERE authorization_id=?',(auth.authorization_id,)).fetchone()
        if row['phase']!='discovering' or row['locked_hash']:raise ValueError('versions_already_locked')
        for index,task in enumerate(plan['tasks']):
            c.execute('INSERT OR IGNORE INTO jobs(id,scope_key,dataset_id,plan_json,status) VALUES(?,?,?,?,?)',
                (task['id'],task['scope_key'],task['dataset_id'],encoded(task),'planned'))
            c.execute('UPDATE version_selections SET job_id=? WHERE authorization_id=? AND selection_index=?',
                (task['id'],auth.authorization_id,index))
            if not pinned:c.execute('UPDATE datasets SET enabled=1 WHERE dataset_id=?',(task['dataset_id'],))
        c.execute("UPDATE version_batches SET phase='locked',locked_hash=?,plan_json=?,locked_at=? WHERE authorization_id=?",
            (plan['scope_hash'],encoded(plan),now(),auth.authorization_id))
    return plan


def version_result(store, identity, outcomes=None):
    from .batch_quality import task_quality
    entry=binding_entry(store,identity);auth=VersionAuthorization.model_validate_json(entry['authorization_json'])
    with store.connect() as c:
        snapshots=[dict(r) for r in c.execute('SELECT * FROM version_selections WHERE authorization_id=? ORDER BY selection_index',(identity,))]
        calls=[dict(r) for r in c.execute('''SELECT c.*,v.selection_index,v.phase AS request_phase
            FROM calls c JOIN version_calls v ON c.id=v.call_id WHERE c.grant_id=? ORDER BY started_at,id''',(identity,))]
    qualities=[];observations=[]
    for row in snapshots:
        observations.append(dict(selection=json.loads(row['fixed_json']),job_id=row['job_id'],
            initial=json.loads(row['initial_schema_json']) if row['initial_schema_json'] else None,
            recheck=json.loads(row['recheck_schema_json']) if row['recheck_schema_json'] else None))
        own=[r for r in calls if r['selection_index']==row['selection_index']]
        measured=task_quality(store,row['job_id']) if row['job_id'] else dict(metrics={},status='not_bound')
        fresh=row['job_id'] and store.job(row['job_id'])['grant_id']==identity
        if not fresh:measured.update(metrics={},csv_processed_rows=None,csv_returned_rows=None,coverage_complete=False)
        measured.update(http_requests=len(own),observed_http_responses=sum(c['http_status'] is not None for c in own),
            poll_requests=sum(c['operation']=='poll_download' for c in own),
            file_bytes_received=sum(c['response_bytes'] for c in own if c['operation']=='download_file'),
            received_bytes=sum(c['response_bytes'] for c in own),fresh_execution=bool(fresh))
        qualities.append(measured)
    return dict(authorization_id=identity,execution_id=auth.execution_id,fixed_hash=entry['fixed_hash'],
        scope_hash=entry['locked_hash'],phase=entry['phase'],error_code=entry['error_code'],
        plan=json.loads(entry['plan_json']) if entry['plan_json'] else None,snapshots=observations,
        calls=calls,qualities=qualities,outcomes=outcomes or [],network_requests=len(calls),
        poll_count=sum(c['operation']=='poll_download' for c in calls),
        file_bytes=sum(c['response_bytes'] for c in calls if c['operation']=='download_file'),
        cost_estimate_usd='0',synthetic=bool(entry['synthetic']))


def execute_with_versions(store,engine,legacy,config,authorization,*,session=None,sleeper=time.sleep,synthetic=False):
    from ...multi_source.types import ProviderError,legacy_network_client
    from ...worker.acra_pilot import FilteredDownloadTransport, SUCCESSOR_PILOT
    if legacy_network_client(session):
        raise ProviderError('worker_execution_required')
    from .batch_executor import metadata_schema,execute_batch
    pilot=type(session) is FilteredDownloadTransport
    if session is not None and not (synthetic or pilot):raise ValueError('injected_transport_requires_test_mode')
    scope=None
    if pilot:
        if session.synthetic!=synthetic or not authorization.get('live_company_only'):
            raise ValueError('fixed_c_pilot_scope')
        scope,_=session.require_bound(store,authorization['authorization_id'])
    pinned=bool(scope and session.pinned)
    auth=authorize_versions(store,config,authorization,synthetic=synthetic,pilot_bound=pilot,pinned=pinned)
    with store.connect(write=True) as c:
        entry=c.execute('SELECT * FROM version_batches WHERE authorization_id=?',(auth.authorization_id,)).fetchone()
        if entry['phase']!='authorized':raise ValueError('version_batch_already_started')
        if not all(getattr(legacy.rights,k)=='permitted' for k in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
            raise ValueError('registry_rights_denied')
        c.execute("UPDATE version_batches SET phase='discovering' WHERE authorization_id=?",(auth.authorization_id,))
    outcomes=[]
    try:
        if pinned:
            from .batch import normalize_version
            snapshot=scope['pinned_snapshot']; fields={item['source_field']:item for item in snapshot['fields']}
            schema=dict(dataset_id=snapshot['dataset_id'],source_version=normalize_version(snapshot['timestamps']['lastUpdatedAt']),
                columns=CANDIDATE_COLUMNS,metadata_ids={key:fields[name]['metadata_id'] for key,name in CANDIDATE_COLUMNS.items()},
                data_types={key:fields[name]['mapping']['dataType'] for key,name in CANDIDATE_COLUMNS.items()},
                snapshot_id=snapshot['snapshot_id'],binding_sha256=scope['binding_sha256'],
                prior_metadata_call_id=scope['prior_call_id'])
            with store.connect(write=True) as c:
                c.execute('UPDATE version_selections SET initial_schema_json=?,checked_at=? WHERE authorization_id=? AND selection_index=0',
                          (encoded(schema),now(),auth.authorization_id))
        for index,selection in enumerate(auth.selections):
            if pinned:break
            def reserve(operation,parameters):
                ticket,delay=reserve_version_call(store,auth.authorization_id,index,operation,phase='discover',config=config)
                sleeper(delay);return ticket
            def finish(ticket,**values):
                with store.connect(write=True) as c:
                    c.execute('UPDATE calls SET ended_at=?,status=?,http_status=?,response_bytes=?,elapsed_seconds=?,diagnostic_json=? WHERE id=?',
                        (now(),values['status'],values['http_status'],values['response_bytes'],values['elapsed_seconds'],
                         encoded(values['diagnostic']) if values['diagnostic'] else None,ticket))
                authority=getattr(store,'request_authority',None)
                if auth.authorization_id.startswith('acra_batch_worker_') and authority is not None:
                    authority.finish(ticket,values)
            client=FilteredDownloadClient(reserve=reserve,finish=finish,session=session,sleeper=sleeper,
                dataset_id=selection.dataset_id,side=selection.side,code=selection.code,maximum_requests=1,
                min_interval=13 if auth.live_company_only else 12.1,live_company_only=auth.live_company_only)
            schema=metadata_schema(store,selection.model_dump(),client.metadata())
            if schema['columns']!=CANDIDATE_COLUMNS or any(v=='boolean' for v in schema['data_types'].values()):
                raise FilteredDownloadError('metadata_schema_incompatible')
            if scope is not None and scope.get('schema_sha256') and (
                    signature(schema)!=scope['schema_sha256'] or schema['source_version']!=scope['live_version']):
                raise FilteredDownloadError('source_version_or_schema_changed')
            with store.connect(write=True) as c:
                ticket=c.execute('SELECT call_id FROM version_calls WHERE authorization_id=? AND selection_index=?',(auth.authorization_id,index)).fetchone()[0]
                c.execute('UPDATE version_selections SET initial_schema_json=?,initial_call_id=?,checked_at=? WHERE authorization_id=? AND selection_index=?',
                    (encoded(schema),ticket,now(),auth.authorization_id,index))
        successor_execution=scope['execution_id'] if pinned and scope['pilot']==SUCCESSOR_PILOT else None
        plan=bind_versions(store,config,auth,pinned=pinned,successor_execution=successor_execution)
        execution_view=dict(kind='acra_batch_v1',authorization_id=auth.authorization_id,actor=auth.actor,
            reference=auth.reference,issued_at=auth.issued_at,scope_hash=plan['scope_hash'],
            task_ids=[t['id'] for t in plan['tasks']],maximum_requests=auth.maximum_requests,
            maximum_polls_per_task=auth.maximum_polls_per_task,mode='execute',include_discovery=False)
        with store.connect(write=True) as c:c.execute("UPDATE version_batches SET phase='running' WHERE authorization_id=?",(auth.authorization_id,))
        result=execute_batch(store,engine,legacy,config,execution_view,session=session,sleeper=sleeper,synthetic=synthetic)
        outcomes=result['outcomes']
        phase='failed' if any(o['status'] in {'failed','interrupted','uncertain_initiation','budget_exhausted'} for o in outcomes) else 'waiting' if any(o['status']=='waiting' for o in outcomes) else 'completed'
        error=next((o.get('error_code') for o in outcomes if o.get('error_code')),None)
        with store.connect(write=True) as c:c.execute('UPDATE version_batches SET phase=?,error_code=? WHERE authorization_id=?',(phase,error,auth.authorization_id))
    except (FilteredDownloadError,ValueError,KeyboardInterrupt) as error:
        code=error.code if isinstance(error,FilteredDownloadError) else 'cancelled' if isinstance(error,KeyboardInterrupt) else str(error)
        if code not in {'cancelled','historical_job_preserved','version_discovery_incomplete','versions_already_locked'} and not isinstance(error,FilteredDownloadError):code='version_binding_validation'
        with store.connect(write=True) as c:c.execute("UPDATE version_batches SET phase='failed',error_code=? WHERE authorization_id=?",(code,auth.authorization_id))
    except Exception:
        with store.connect(write=True) as c:c.execute("UPDATE version_batches SET phase='failed',error_code='local_processing_error' WHERE authorization_id=?",(auth.authorization_id,))
    return version_result(store,auth.authorization_id,outcomes)
