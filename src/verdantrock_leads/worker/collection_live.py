"""Attended ACRA collection rights and execution on the existing authorities."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field
from ..api.auth import ApiError
from ..b2b_sources.acra.collection_plan import (
    BatchLimits, BatchSelection, COLUMNS, DatasetProfile, IndustryQuery, load_catalog,
)
from ..b2b_sources.acra.rights_revisions import ReviewTerms
from ..b2b_sources.acra.rights_revisions import RetentionTerms, RightsError
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint, stable_id
from ..lead_collection.router import CountrySourceRouter
from .contracts import AcraCollectionAuthorization, TaskSpec, WorkerError, task_hash


ROOT = Path(__file__).resolve().parents[3]
PILOT_SHARDS = ('A', 'Others')
PLAN_COMMAND = 'acra_collection_attended_batch'
PLAN_KIND = 'acra_collection_batch'
RIGHTS_COMMAND = 'acra_collection_rights_approved'
DEFAULT_DAILY_REQUESTS = 6
PILOT_DAILY_REQUESTS = 30
PILOT_BATCH_REQUESTS = 12
MODE = 'acra_collection_observed_v1'
PREFIX = 'acra_collection_once_'
QUOTA_KIND = 'acra_collection_quota_policy'
QUOTA_COMMAND = 'acra_collection_quota_approved'
CONTROL_KIND = 'acra_collection_control'
CONTROL_COMMAND = 'acra_collection_batch_control'
SOURCE_STOPS = {'api_http_error', 'rate_limit_busy', 'network_error', 'unsafe_resume'}
REQUESTS_PER_CHILD = 6
STANDING_QUEUE = 'standing_utc_queue_v1'


class LiveCollectionScope(IndustryQuery):
    batch_id: UUID
    dataset: DatasetProfile
    maximum_records: int = Field(default=20, ge=1, le=20)
    daily_requests: int = Field(ge=PILOT_BATCH_REQUESTS,le=PILOT_DAILY_REQUESTS)

    @property
    def exact_selection(self):
        return self.dataset.shard,self.dataset.dataset_id,self.side,self.code

    @property
    def row_filters(self):
        return {2:'Local Company',3:'Live Company',5 if self.side=='primary' else 7:self.code}

    @property
    def wire_columns(self):
        return COLUMNS


def pilot_datasets(directory=None):
    rows = load_catalog(directory or ROOT/'config').datasets
    return tuple(next(row for row in rows if row.shard==shard) for shard in PILOT_SHARDS)


def standing_datasets():
    from ..b2b_sources.acra.automation_admission import profiles

    return tuple(dataset for dataset,_ in profiles().values())


def approve_collection_rights(registry, actor, operation, terms, datasets, *, verify_owner, standing_scope=False,
                              queries_by_dataset=None):
    """All dataset decisions share one transaction and original Owner session."""
    datasets=tuple(datasets)
    eligible=standing_datasets() if standing_scope else pilot_datasets()
    if (not isinstance(terms,ReviewTerms) or terms.processing_country!='CN'
            or not datasets or datasets!=tuple(row for row in eligible if row in datasets)):
        raise ApiError('acra_rights_review_invalid',422)
    selected=[registry.for_dataset(dataset) for dataset in datasets]
    payload=dict(binding=registry.binding,terms=terms.model_dump(mode='json'),
                 datasets=[dict(id=r.dataset_id,shard=r.shard,evidence=r.evidence) for r in selected])
    queries = {}
    if queries_by_dataset is not None:
        if not standing_scope or set(queries_by_dataset) != {r.dataset_id for r in selected}:
            raise ApiError('acra_rights_review_invalid',422)
        queries = {dataset:tuple(IndustryQuery.model_validate(query) for query in choices)
                   for dataset,choices in queries_by_dataset.items()}
        for item in payload['datasets']:
            item['queries'] = [query.model_dump(mode='json') for query in queries[item['id']]]

    def work(con, _):
        registry._verified(con,actor,verify_owner)
        revisions=[r.write_revision(con,actor,operation,terms,approved_queries=queries.get(r.dataset_id)) for r in selected]
        for revision in revisions:
            registry.management._audit(con,actor.employee_id,revision['id'],'acra_rights_approved')
        return dict(state='approved',revisions=revisions,execution_authorized=False)

    return registry.management._command(actor,operation,None,RIGHTS_COMMAND,None,payload,work,admin=True)


def completeness(status, error, *, committed, source_coverage=None):
    """Transaction success provides no proof of publisher-side coverage."""
    if status=='needs_reconciliation':
        return 'UNKNOWN'
    if error in {'row_limit','file_size_limit','resource_limit'}:
        return 'OVER_LIMIT'
    if status=='partial':
        return 'PARTIAL'
    if committed and source_coverage in {'COMPLETE','TRUNCATED'}:
        return source_coverage
    return 'UNKNOWN'


def collection_terms():
    return ReviewTerms(processing_country='CN',storage_country='CN',local_only_attested=True)


def append_policy(registry, actor, operation, *, verify_owner, maximum=PILOT_DAILY_REQUESTS):
    """Quota policy is an audited Management decision, without changing Usage rows."""
    if type(maximum) is not int or not PILOT_BATCH_REQUESTS<=maximum<=PILOT_DAILY_REQUESTS:
        raise ApiError('request_budget',422)
    payload=dict(binding=registry.binding,maximum=maximum,period='internal_utc_day')

    def work(con,_):
        registry._verified(con,actor,verify_owner)
        _protect_decisions(con)
        row=registry.management._insert(con,QUOTA_KIND,actor.employee_id,payload,operation)
        return {'id':row['id'],**payload}

    return registry.management._command(actor,operation,None,QUOTA_COMMAND,None,payload,work,admin=True)


def _protect_decisions(con):
    from .acra_standing import CONFIG_KIND, GRANT_KIND

    for event in ('UPDATE','DELETE'):
        con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_automation_no_{event.lower()} BEFORE {event} ON objects
            WHEN OLD.kind IN ('{PLAN_KIND}','{QUOTA_KIND}','{CONTROL_KIND}','{GRANT_KIND}','{CONFIG_KIND}')
            BEGIN SELECT RAISE(ABORT,'immutable ACRA collection decision'); END""")


def _verified_decision(con, management, kind, identity, action):
    """Bind a server-created object to its original operation, actor and audit."""
    row=con.execute('SELECT * FROM objects WHERE kind=? AND natural_key=?',(kind,identity)).fetchone()
    if not row or row['revision']!=0:
        raise WorkerError('authorization_missing')
    command=con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                        (row['owner'],identity)).fetchone()
    value=management._row(row)['value']
    if (not command or json.loads(command['result'])!={'id':row['id'],**value}
            or command['digest']!=fingerprint(dict(action=action,payload=value,target=None,revision=None))
            or not con.execute("SELECT 1 FROM audit WHERE actor=? AND target=? AND action=? AND result='success'",
                               (row['owner'],row['id'],action)).fetchone()):
        raise WorkerError('authorization_scope')
    return value,row['owner']


def policy(registry, *, con=None):
    if con is None:
        with registry.management.connect() as db:
            return policy(registry,con=db)
    row=con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1',(QUOTA_KIND,)).fetchone()
    if not row:
        return DEFAULT_DAILY_REQUESTS
    value,_=_verified_decision(con,registry.management,QUOTA_KIND,row[0],QUOTA_COMMAND)
    maximum=value['maximum']
    if value['binding']!=registry.binding or type(maximum) is not int or not PILOT_BATCH_REQUESTS<=maximum<=30:
        raise WorkerError('request_budget')
    return maximum


def _spec(selection, date):
    from .acra_pilot import readiness_spec
    from ..b2b_sources.acra.batch import load_batch_config, rules

    value=readiness_spec(date).model_dump(mode='json')
    rule = rules(load_batch_config(ROOT/'config')).get(selection.code)
    if rule is None:
        raise WorkerError('authorization_scope')
    value['scope']['industries']=[rule.industry]
    value['acra_selection']=dict(zip(('shard','dataset_id','side','code'),selection.exact_selection,strict=True))
    value['limits']['max_records']=selection.maximum_records
    return TaskSpec.model_validate(value)


def draft_batch(registry, seal, *, maximum_records=20, dataset_ids=None, requests_already_reserved=0,
                standing_batch_id=None, trigger='manual', query=None, query_groups=None):
    now=registry.clock()
    maximum=policy(registry)
    datasets=standing_datasets() if standing_batch_id else pilot_datasets()
    if dataset_ids is not None:
        known={d.dataset_id for d in datasets}
        if not dataset_ids or len(set(dataset_ids))!=len(dataset_ids) or set(dataset_ids)-known:
            raise WorkerError('authorization_scope')
        datasets=tuple(dataset for dataset in datasets if dataset.dataset_id in dataset_ids)
    query = IndustryQuery.model_validate(query) if query is not None else IndustryQuery()
    if standing_batch_id is None and (query.key != IndustryQuery().key or query_groups is not None):
        raise WorkerError('authorization_scope')
    batch_id=standing_batch_id or uuid4()
    profiles={dataset.dataset_id:dataset for dataset in datasets}
    groups=query_groups if query_groups is not None else [(query, datasets)]
    if not groups or len({item.key for item,_ in groups}) != len(groups):
        raise WorkerError('authorization_scope')
    children=[]
    scopes=[]
    for exact, group in groups:
        if (not group or len({item.dataset_id for item in group})!=len(group)
                or any(profiles.get(item.dataset_id)!=item for item in group)):
            raise WorkerError('authorization_scope')
        limits=BatchLimits(requests_per_day=maximum,requests_per_batch=len(group)*REQUESTS_PER_CHILD,
                           requests_per_shard=REQUESTS_PER_CHILD,records_per_task=maximum_records,
                           requests_already_reserved=requests_already_reserved)
        selection=BatchSelection(shards=[item.shard for item in group],codes=[exact.code],match=exact.side)
        routed=CountrySourceRouter.plan_acra_batch(ROOT/'config',selection,limits,batch_id)
        scopes.append(routed['scope_sha256'])
        for task in routed['tasks']:
            if task['status']!='planned' and not standing_batch_id:
                raise WorkerError('request_budget')
            dataset=profiles[task['dataset_id']]
            revision=registry.for_dataset(dataset).require()
            if revision.terms!=collection_terms() or not revision.permits(exact):
                raise RightsError('acra_review_local_storage_unverified')
            selection=LiveCollectionScope(batch_id=batch_id,dataset=dataset,maximum_records=maximum_records,
                                          daily_requests=maximum,code=task['code'],side=task['side'])
            key=(dataset.dataset_id,) if len(groups)==1 else (dataset.dataset_id,*exact.key)
            operation=stable_id(MODE,str(batch_id),*key)
            plan=stable_id(MODE,registry.binding['worker_authority'],operation)
            occurrence=('daily:' if trigger=='schedule' else 'manual:')+operation
            execution=stable_id('worker_execution',registry.binding['worker_authority'],plan,occurrence)
            children.append(dict(selection=selection.model_dump(mode='json'),operation=operation,plan=plan,
                                 execution=execution,rights_revision=revision.revision_id))
    router_scope=scopes[0] if len(scopes)==1 else fingerprint(scopes)
    return dict(batch_id=str(batch_id),binding=registry.binding,seal=seal.value,children=children,
                router_scope_sha256=router_scope,maximum_requests=len(children)*REQUESTS_PER_CHILD,maximum_daily_requests=maximum,
                issued_at=now.isoformat(),valid_until=(now+timedelta(minutes=15)).isoformat())


def approve_batch(registry, actor, draft, *, verify_owner):
    def work(con,_):
        registry._verified(con,actor,verify_owner)
        if (registry.clock()-datetime.fromisoformat(draft['issued_at'])>timedelta(minutes=3)
                or policy(registry,con=con)!=draft['maximum_daily_requests']):
            raise ApiError('authorization_expired',409)
        _protect_decisions(con)
        row=registry.management._insert(con,PLAN_KIND,actor.employee_id,draft,draft['batch_id'])
        return {'id':row['id'],**draft}
    return registry.management._command(actor,draft['batch_id'],None,PLAN_COMMAND,None,draft,work,admin=True)


def last_batch(registry):
    with registry.management.connect() as con:
        row=con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1',(PLAN_KIND,)).fetchone()
        if row:
            return _batch(con,registry,row[0])
    return None


def _batch(con,registry,identity):
    from .acra_standing import DERIVE_ACTION, GRANT_ACTION, GRANT_KIND

    row=con.execute('SELECT owner,value FROM objects WHERE kind=? AND natural_key=?',(PLAN_KIND,identity)).fetchone()
    if row and row['owner']==registry.binding['worker_authority']:
        draft,_=_verified_decision(con,registry.management,PLAN_KIND,identity,DERIVE_ACTION)
        _,employee=_verified_decision(con,registry.management,GRANT_KIND,draft['delegation']['revision'],GRANT_ACTION)
        return draft,employee
    return _verified_decision(con,registry.management,PLAN_KIND,identity,PLAN_COMMAND)


def control_state(con, management, batch_id):
    row=con.execute('SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,\'$.batch_id\')=? ORDER BY rowid DESC LIMIT 1',
                    (CONTROL_KIND,batch_id)).fetchone()
    return _verified_decision(con,management,CONTROL_KIND,row[0],CONTROL_COMMAND)[0]['state'] if row else 'running'


def change_batch_state(registry, actor, operation, batch_id, state, *, verify_owner):
    if state not in {'paused','running','stopped'}:
        raise ApiError('invalid_input',422)
    payload=dict(batch_id=batch_id,state=state)

    def work(con,_):
        registry._verified(con,actor,verify_owner)
        batch,employee=_batch(con,registry,batch_id)
        current=control_state(con,registry.management,batch_id)
        transitions={'paused':{'running'},'running':{'paused'},'stopped':{'running','paused'}}
        if employee!=actor.employee_id or batch['binding']!=registry.binding or current not in transitions[state]:
            raise ApiError('authorization_scope',403)
        _protect_decisions(con)
        row=registry.management._insert(con,CONTROL_KIND,actor.employee_id,payload,operation)
        return {'id':row['id'],**payload}
    return registry.management._command(actor,operation,None,CONTROL_COMMAND,None,payload,work,admin=True)


class CollectionRightsAccess:
    """An observation keeps its original expiry under an approved additive review."""
    def __init__(self, registry):
        self.management=registry.management
        self.registries=[registry,*(registry.for_dataset(dataset) for dataset in standing_datasets() if dataset.shard!='C')]

    def current(self):
        valid=[]
        with self.management.connect() as con:
            for registry in self.registries:
                try:
                    valid.extend(revision.revision_id for revision in registry.content_revisions(con=con))
                except RightsError:
                    pass
        return tuple(valid)

    def require(self, revision=None):
        current=self.current()
        if not current or (revision is not None and revision not in current):
            raise RightsError('acra_candidate_rights_unverified')
        return revision or current[0]


def recent_batches(registry,service,candidates):
    with registry.management.connect() as con:
        rows=con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 8',(PLAN_KIND,)).fetchall()
        batches=[_batch(con,registry,row[0]) for row in rows]
    return [summary(registry,service,candidates,latest=row) for row in batches]


def standing_budget_wait(con, quota, now, *, timeout_seconds):
    """A fresh child needs a full request allowance inside one UTC day."""
    used, reset_at=quota.day_usage(con,now)
    if used+REQUESTS_PER_CHILD>quota.daily_attempts or now+timedelta(seconds=timeout_seconds)>=reset_at:
        return reset_at
    return None


def summary(registry, service, candidates, *, latest=None):
    latest=latest or last_batch(registry)
    if not latest:
        return None
    batch,_=latest
    rows=[]
    for child in batch['children']:
        execution=child['execution']
        try:
            run=service.run(execution)
        except WorkerError as error:
            if error.code!='not_found':
                raise
            run={}
        receipt=candidates.receipt(execution)
        accounting=run.get('provider_execution') or {}
        status,error=run.get('status','queued'),(accounting.get('last_error') or run.get('error_code'))
        if status=='completed':
            error=None
        unknown=bool(run.get('external_pending') and status!='running') or status=='needs_reconciliation'
        if unknown:
            status='needs_reconciliation'
        rows.append(dict(shard=child['selection']['dataset']['shard'],execution_id=execution,
                         code=child['selection']['code'],side=child['selection']['side'],
                         status=status,error=error,committed=bool(receipt and receipt['committed']),
                         observations=receipt['candidate_count'] if receipt else 0,
                         quality=receipt.get('quality',{}) if receipt else {},
                         requests=accounting.get('canonical_reservations',0),settled=accounting.get('settled_calls',0),
                         completeness=completeness(status,error,committed=bool(receipt))))
    parked_until=None
    with registry.management.connect() as con:
        state=control_state(con,registry.management,batch['batch_id'])
        delegation=batch.get('delegation') or {}
        if state=='running' and delegation.get('trigger')=='schedule':
            from .acra_standing import configuration

            config=configuration(registry,con=con)
            if (not config or not config['settings']['enabled'] or config['revision']!=delegation['schedule_revision']):
                if any(row['status']=='running' for row in rows):
                    state='stopping'
                elif any(row['status']=='queued' for row in rows):
                    state='partial' if any(row['committed'] for row in rows) else 'stopped'
    if state in {'paused','stopped'}:
        if any(row['status']=='needs_reconciliation' for row in rows):
            state='needs_reconciliation'
        elif any(row['status']=='running' for row in rows):
            state='pausing' if state=='paused' else 'stopping'
    if state=='running':
        if any(row['status']=='needs_reconciliation' for row in rows):
            state='needs_reconciliation'
        elif any(row['status']=='closed_unresolved' for row in rows):
            state='partial' if any(row['committed'] for row in rows) else 'closed_unresolved'
        elif any(row['error'] in SOURCE_STOPS for row in rows):
            state='source_blocked'
        elif all(row['status'] not in {'queued','running'} for row in rows):
            state=('completed' if all(row['committed'] for row in rows) else 'closed_unresolved'
                   if all(row['status']=='closed_unresolved' for row in rows) else 'partial')
        elif registry.clock()>=datetime.fromisoformat(batch['valid_until']):
            state='expired'
    if (state=='running' and delegation.get('queue')==STANDING_QUEUE
            and not any(row['status']=='running' for row in rows)):
        from .acra_quota import AcraCQuota
        from .acra_standing import verify_delegation

        try:
            with registry.management.connect() as con:
                verify_delegation(registry,con,batch)
                if policy(registry,con=con)!=batch['maximum_daily_requests']:
                    raise WorkerError('authorization_scope')
            now=registry.clock()
            next_child=next(child for child,row in zip(batch['children'],rows,strict=True) if row['status']=='queued')
            selection=LiveCollectionScope.model_validate(next_child['selection'])
            issued=datetime.fromisoformat(batch['issued_at']).astimezone(timezone.utc)
            deadline=_spec(selection,issued.date()).timeout_seconds
            valid_until=datetime.fromisoformat(batch['valid_until'])
            with service.store.connect() as con:
                parked_until=standing_budget_wait(con,AcraCQuota(batch['maximum_daily_requests']),now,timeout_seconds=deadline)
            earliest=parked_until or now
            if earliest+timedelta(seconds=deadline)>=valid_until:
                state='expired'
            elif parked_until:
                state='waiting_budget'
        except WorkerError:
            state='authorization_blocked'
    result=dict(batch_id=batch['batch_id'],state=state,children=rows,maximum_requests=batch['maximum_requests'],
                trigger=batch.get('delegation',{}).get('trigger','manual'),started_at=batch['issued_at'],
                excluded=batch.get('excluded',{}),
                actual_requests=sum(row['requests'] for row in rows),actual_cost_microusd=0,
                candidate_totals={k:sum(row['quality'].get(k,0) for row in rows) for k in ('new','duplicate','conflict','updated')},
                completeness='PARTIAL' if state=='partial' or (state=='waiting_budget' and any(row['committed'] for row in rows))
                else 'UNKNOWN')
    if state=='waiting_budget':
        result['resume_not_before']=parked_until.isoformat()
    return result


class CollectionLiveApproval:
    """Admit precisely one child of one signed native batch."""
    def __init__(self, registry, employee, draft, child, verify_session):
        self.registry,self.employee,self.verify_session=registry,employee,verify_session
        self.batch_id,self.operation=draft['batch_id'],child['operation']
        self.grant_id=PREFIX+self.operation
        self.selection=LiveCollectionScope.model_validate(child['selection'])
        self.trigger=draft.get('delegation',{}).get('trigger','manual')
        self.delegated='delegation' in draft
        if self.selection.dataset not in (standing_datasets() if self.delegated else pilot_datasets()):
            raise WorkerError('authorization_scope')
        if not self.delegated and self.selection.key != IndustryQuery().key:
            raise WorkerError('authorization_scope')
        self.rights_registry=registry.for_dataset(self.selection.dataset)

    def validate(self, context):
        from .acra_standing import verify_delegation

        now=context.service.clock()
        with self.registry.management.connect() as con:
            draft,owner=_batch(con,self.registry,self.batch_id)
            child=next((row for row in draft['children'] if row['operation']==self.operation),None)
            if 'delegation' in draft:
                verify_delegation(self.registry,con,draft,child)
            elif not self.verify_session(con,now):
                raise WorkerError('authorization_expired')
            state=control_state(con,self.registry.management,self.batch_id)
            # An issued request retains its original booking and can settle.
            if state not in {'running','paused','stopped'}:
                raise WorkerError('authorization_scope')
            maximum=policy(self.registry,con=con)
        if not child or maximum!=self.selection.daily_requests or draft['maximum_daily_requests']!=maximum:
            raise WorkerError('authorization_scope')
        try:
            rights=self.rights_registry.require(child['rights_revision'])
        except RightsError:
            raise WorkerError('source_rights') from None
        binding,run=self.registry.binding,context.run
        issued=datetime.fromisoformat(draft['issued_at'])
        until=datetime.fromisoformat(draft['valid_until'])
        spec=_spec(self.selection,issued.astimezone(timezone.utc).date())
        if (not issued<=now<until or owner!=self.employee or rights.terms!=collection_terms()
                or not rights.permits(self.selection)
                or binding!=draft['binding'] or child['selection']!=self.selection.model_dump(mode='json')
                or context.execution_id!=child['execution'] or run['plan_id']!=child['plan']
                or run['trigger_kind']!=self.trigger or run['scope_hash']!=task_hash(spec)
                or run['authorization_id']!=self.grant_id or context.service.authority_id!=binding['worker_authority']
                or Path(context.service.path)!=self.registry.management.path.parent/'worker.sqlite3'):
            raise WorkerError('authorization_scope')
        return dict(dataset_id=self.selection.dataset.dataset_id,seal=draft['seal'],
            candidate_path=binding['candidate'],protocol_path=binding['protocol'],
            owner_scope_sha256=fingerprint(dict(draft=draft,child=child)),
            valid_until=draft['valid_until'],rights_revision=rights.revision_id,state=state),rights.rights

    def stage(self, service, draft, child):
        from .acra_quota import AcraCQuota, require_source_available
        from .observed_acra import CHILD_PREFIX, ObservedPilot
        from .observed_live import unfinished_execution
        from .service import stamp

        issued=datetime.fromisoformat(draft['issued_at'])
        spec=_spec(self.selection,issued.astimezone(timezone.utc).date())
        execution,plan=child['execution'],child['plan']
        context=SimpleNamespace(service=service,execution_id=execution,run=dict(plan_id=plan,
            scope_hash=task_hash(spec),authorization_id=self.grant_id,trigger_kind=self.trigger))
        scope,rights=self.validate(context)
        if scope['state']!='running':
            raise WorkerError('plan_paused')
        adapter=service.provider_registry.adapter
        if adapter.transport.approval is not self:
            raise WorkerError('authorization_scope')
        adapter.validate(spec,service.path)
        grant=AcraCollectionAuthorization(authorization_id=self.grant_id,authority_id=service.authority_id,
            scope_hash=task_hash(spec),valid_from=issued,valid_until=scope['valid_until'],
            maximum_requests_per_day=self.selection.daily_requests,
            license_version=adapter.permission_version,version_policy='discover_then_lock',actor=self.employee,
            reference=('Standing' if self.delegated else 'Attended')+' DEV_LOCAL ACRA collection child')
        pilot=ObservedPilot(execution,self.operation,plan,service.authority_id,grant.scope_hash,self.grant_id,
            rights.model_dump_json(),grant.valid_until,scope['rights_revision'],scope['owner_scope_sha256'],
            collection=self.selection,trigger=self.trigger,metadata_retry=self.delegated)
        with service.store.queue_write('collection') as con:
            prior=con.execute('SELECT status,started_at,external_pending,authorization_id,scope_hash,plan_id FROM worker_runs WHERE id=?',
                              (execution,)).fetchone()
            pending=unfinished_execution(con)
            if (service._governed(con) or pending and pending[0]!=execution
                    or prior and tuple(prior)!=('queued',None,0,self.grant_id,grant.scope_hash,plan)):
                raise WorkerError('unsafe_resume')
            service._emergency_gate(con,'sg_acra')
            quota=AcraCQuota(self.selection.daily_requests)
            now=service.clock()
            require_source_available(con,now)
            if draft.get('delegation',{}).get('queue')==STANDING_QUEUE:
                if now+timedelta(seconds=spec.timeout_seconds)>=grant.valid_until:
                    raise WorkerError('authorization_expired')
                insufficient=standing_budget_wait(con,quota,now,timeout_seconds=spec.timeout_seconds)
            else:
                insufficient=quota.day_usage(con,now)[0]+REQUESTS_PER_CHILD>quota.daily_attempts
            if insufficient:
                raise WorkerError('request_budget')
            if not prior:
                service._insert_plan(con,spec,False,identity=plan)
                con.execute('INSERT INTO worker_authorizations(id,grant_json) VALUES(?,?)',
                            (self.grant_id,grant.model_dump_json()))
                con.execute("""INSERT INTO worker_runs(id,plan_id,occurrence_key,trigger_kind,spec_json,scope_hash,
                    authorization_id,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)""",
                    (execution,plan,('daily:' if self.trigger=='schedule' else 'manual:')+self.operation,self.trigger,spec.model_dump_json(),grant.scope_hash,
                     self.grant_id,'queued',stamp(service.clock())))
                with service.store.queue_scope(con,'request'):
                    con.execute('INSERT INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                                (execution,CHILD_PREFIX+stable_id(MODE,service.authority_id,execution),pilot.seal))
                service._event(con,execution,'queued')
        adapter.observed_pilot=pilot
        adapter.observed_delay=None
        adapter.observed_rights_registry=self.rights_registry
        return execution
