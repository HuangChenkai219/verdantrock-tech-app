"""Authorized sequential ACRA batch execution with durable scope and phase guards."""
from __future__ import annotations

from datetime import datetime,timezone,timedelta
import json
from typing import Literal
from uuid import uuid4
import time

from pydantic import Field

from ..models import SafeModel
from .batch import BatchStore,BatchConfig,encoded,signature,now,ingest_csv,hash_task_scope,rules,normalize_version
from .adapter import parse_metadata,ACRAError
from .filtered_download import CANDIDATE_COLUMNS
from .filtered_transport import FilteredDownloadClient,FilteredDownloadError,download_body
from .pinned_csv import COLUMNS
from .pinned_csv_evidence import retain_response


class BatchAuthorization(SafeModel):
    kind: Literal['acra_batch_v1']
    authorization_id: str = Field(pattern=r'^acra_batch_[a-zA-Z0-9_-]{5,80}$')
    actor: str = Field(min_length=1,max_length=120)
    reference: str = Field(min_length=15,max_length=1000)
    issued_at: datetime
    scope_hash: str = Field(pattern=r'^[a-f0-9]{64}$')
    task_ids: list[str] = Field(max_length=100)
    maximum_requests: int = Field(ge=1,le=600)
    maximum_polls_per_task: int = Field(ge=1,le=3)
    mode: Literal['execute','resume','discovery'] = 'execute'
    include_discovery: bool = False


def scope_hash(store: BatchStore, ids: list[str],*,include_discovery=False) -> str:
    return hash_task_scope([json.loads(store.job(i)['plan_json']) for i in sorted(ids)],include_discovery=include_discovery)


def claim_grant(store,authorization,config):
    from .version_binding import binding_entry,validate_execution_view
    try:grant=BatchAuthorization.model_validate(authorization)
    except (ValueError,TypeError):raise ValueError('invalid_batch_authorization') from None
    if (grant.issued_at.tzinfo is None or grant.maximum_requests>config.max_requests
        or grant.maximum_polls_per_task>config.max_polls_per_task
        or len(grant.task_ids)!=len(set(grant.task_ids))):raise ValueError('authorization_scope')
    expected=signature({'collection_id':2,'mode':'discovery'}) if grant.mode=='discovery' else scope_hash(store,grant.task_ids,include_discovery=grant.include_discovery)
    if grant.scope_hash!=expected or (grant.mode!='discovery' and not grant.task_ids) or (grant.mode=='discovery' and grant.task_ids):raise ValueError('authorization_scope')
    bound=binding_entry(store,grant.authorization_id)
    if bound:
        validate_execution_view(bound,grant)
        return grant
    with store.connect(write=True) as c:
        previous=c.execute('SELECT * FROM grants WHERE id=?',(grant.authorization_id,)).fetchone()
        if previous:
            if (previous['scope_hash']!=expected or previous['maximum_requests']!=grant.maximum_requests
                or previous['maximum_polls']!=grant.maximum_polls_per_task
                or previous['tasks_json']!=encoded(sorted(grant.task_ids))):raise ValueError('authorization_conflict')
        else:c.execute('INSERT INTO grants VALUES(?,?,?,?,?,?,?,?)',
            (grant.authorization_id,expected,encoded(sorted(grant.task_ids)),grant.maximum_requests,
             grant.maximum_polls_per_task,grant.issued_at.isoformat(),grant.actor,grant.reference))
    return grant


def claim_job(store,identity,grant):
    token=str(uuid4());current=datetime.now(timezone.utc)
    with store.connect(write=True) as c:
        row=c.execute('SELECT * FROM jobs WHERE id=?',(identity,)).fetchone()
        if not row:raise ValueError('job_not_found')
        if row['status'] in {'completed','partial','skip_unchanged'}:raise ValueError('job_already_observed')
        if row['lease_token'] and row['lease_expires_at'] and datetime.fromisoformat(row['lease_expires_at'])>current:raise ValueError('job_busy')
        if row['status'] in {'initiating','uncertain_initiation'}:raise ValueError('initiation_outcome_unknown')
        if row['status'] in {'failed','downloading','interrupted','budget_exhausted','waiting'} and grant.mode!='resume':raise ValueError('resume_authorization_required')
        c.execute('UPDATE jobs SET lease_token=?,lease_expires_at=?,grant_id=?,last_attempt_at=? WHERE id=?',
            (token,(current+timedelta(minutes=5)).isoformat(),grant.authorization_id,current.isoformat(),identity))
    return token


def metadata_schema(store,task,payload):
    """Each shard's titles, field IDs, raw names and version are independently checked."""
    try:
        schema=parse_metadata(payload,task['dataset_id'])
        if (schema.name!=f"ACRA Information on Corporate Entities ('{task['shard']}')" or schema.release_at is None
                or schema.release_at.tzinfo is None or payload['data'].get('format','').casefold()!='csv'):
            raise ValueError
        metadata=payload['data']['columnMetadata']['metaMapping']
        columns={field:metadata[key]['name'] for field,key in schema.columns.items()}
        import re
        if (set(columns)!=set(CANDIDATE_COLUMNS) or len(set(columns.values()))!=9
            or any(not isinstance(name,str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,119}',name) for name in columns.values())):raise ValueError
        types={}
        for field,key in schema.columns.items():
            dtype=metadata[key].get('dataType')
            types[field]=dtype if type(dtype) is int and 0<=dtype<=100 else dtype.casefold() if isinstance(dtype,str) and dtype.casefold() in {'text','date','datetime','number','integer','string','boolean'} else None
        value=dict(dataset_id=schema.dataset_id,source_version=normalize_version(schema.release_at.isoformat()),
                   columns=columns,metadata_ids=schema.columns,data_types=types)
    except (ACRAError,KeyError,ValueError,TypeError):raise FilteredDownloadError('metadata_schema') from None
    with store.connect(write=True) as c:
        previous=c.execute('SELECT * FROM datasets WHERE dataset_id=?',(task['dataset_id'],)).fetchone()
        if previous and previous['schema_json'] and previous['schema_json']!=encoded(value):
            c.execute('INSERT OR IGNORE INTO schema_history VALUES(?,?,?,?,?,?)',
                (str(uuid4()),task['dataset_id'],previous['source_version'],previous['schema_hash'] or signature(json.loads(previous['schema_json'])),previous['schema_json'],now()))
        c.execute('INSERT OR IGNORE INTO schema_history VALUES(?,?,?,?,?,?)',
            (str(uuid4()),task['dataset_id'],value['source_version'],signature(value),encoded(value),now()))
        c.execute("UPDATE datasets SET source_version=?,last_modified=?,schema_json=?,schema_hash=?,status='schema_checked',last_checked_at=? WHERE dataset_id=?",
            (value['source_version'],value['source_version'],encoded(value),signature(value),now(),task['dataset_id']))
    return value


def file_rejection(client, captured, code, error=None):
    manifest = captured[1] if captured else None
    digest = manifest['csv_sha256'] if manifest else getattr(error, 'csv_sha256', None)
    size = manifest['file_bytes'] if manifest else client.download_bytes
    diagnostic = getattr(error, 'rejection', None) or dict(code=code,
        stage='candidate_commit' if code=='local_processing_error' and captured else
              'evidence' if code.startswith('csv_evidence_') else 'file_transfer',
        line=None, field=None, actual_fields=None, expected_fields=len(COLUMNS))
    return dict(candidate_admission='rejected', file_bytes=size, csv_sha256=digest,
                file_response=manifest or client.file_response,
                csv_rejection=dict(diagnostic, file_bytes=size, csv_sha256=digest))


def execute_batch(store,engine,legacy,config,authorization,*,session=None,sleeper=time.sleep,synthetic=False,
                  schema_preflight_task_ids: tuple[str,...]=(),maximum_requests_per_task: int|None=None):
    """No network before validated grant; recorded failure/cancellation consumes quota.

    Phase initiating is committed before HTTP. An unknown initiation is never
    automatically repeated. Waiting jobs resume with the same immutable task,
    explicit resume authorization and durable quota; short-lived URLs stay in RAM.
    A caller with explicit human authorization may nominate selected disabled
    jobs for metadata-only admission. They remain disabled until their own
    structure and pinned version pass. Normal callers cannot auto-enable shards.
    """
    from ...multi_source.types import ProviderError,legacy_network_client
    from ...worker.acra_pilot import FilteredDownloadTransport, SUCCESSOR_PILOT
    if legacy_network_client(session):
        raise ProviderError('worker_execution_required')
    pilot=type(session) is FilteredDownloadTransport
    pinned_scope=None
    if pilot:
        if session.synthetic!=synthetic:raise ValueError('fixed_c_pilot_scope')
        scope,_=session.require_bound(store,authorization['authorization_id'])
        if session.pinned:pinned_scope=scope
    grant=claim_grant(store,authorization,config);outcomes=[]
    from .version_binding import VersionAuthorization,binding_entry,reserve_version_call,selection_index,initial_schema,record_recheck
    bound=binding_entry(store,grant.authorization_id)
    live_company_only=bool(bound and VersionAuthorization.model_validate_json(bound['authorization_json']).live_company_only)
    if live_company_only and not (synthetic or pilot) or pilot and not live_company_only:raise ValueError('fixed_c_pilot_scope')
    admission=set(schema_preflight_task_ids)
    if admission-set(grant.task_ids) or len(admission)!=len(schema_preflight_task_ids) or (admission and grant.mode!='execute'):
        raise ValueError('schema_admission_scope')
    if maximum_requests_per_task is not None and (type(maximum_requests_per_task) is not int
            or not 1<=maximum_requests_per_task<=grant.maximum_requests):raise ValueError('task_request_scope')
    if session is not None and not (synthetic or pilot):raise ValueError('injected_transport_requires_test_mode')
    if not all(getattr(legacy.rights,key)=='permitted' for key in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
        raise ValueError('registry_rights_denied')
    def callbacks(task_id,token):
        def reserve(operation,parameters):
            if bound:
                index=selection_index(store,grant.authorization_id,task_id)
                ticket,delay=reserve_version_call(store,grant.authorization_id,index,operation,
                    phase='execute',config=config,job_id=task_id,token=token)
                sleeper(delay)
                return ticket
            delay=0
            with store.connect(write=True) as c:
                if task_id:
                    owner=c.execute('SELECT lease_token FROM jobs WHERE id=?',(task_id,)).fetchone()
                    if not owner or owner[0]!=token:raise FilteredDownloadError('job_lease_lost')
                rows=c.execute('SELECT * FROM calls WHERE grant_id=?',(grant.authorization_id,)).fetchall()
                if len(rows)>=grant.maximum_requests:raise FilteredDownloadError('grant_request_limit')
                if task_id and maximum_requests_per_task is not None and sum(r['job_id']==task_id for r in rows)>=maximum_requests_per_task:
                    raise FilteredDownloadError('task_request_limit')
                if operation=='poll_download' and sum(r['job_id']==task_id and r['operation']==operation for r in rows)>=grant.maximum_polls_per_task:
                    raise FilteredDownloadError('grant_poll_limit')
                if grant.mode=='discovery' and (operation!='discovery' or rows):raise FilteredDownloadError('discovery_limit')
                if operation=='discovery' and (grant.mode!='discovery' and not grant.include_discovery or any(r['operation']=='discovery' for r in rows)):
                    raise FilteredDownloadError('discovery_limit')
                ticket=str(uuid4())
                last=c.execute('SELECT max(started_at) FROM calls').fetchone()[0]
                current=datetime.now(timezone.utc)
                scheduled=max(current,datetime.fromisoformat(last)+timedelta(seconds=config.min_interval_seconds)) if last else current
                delay=max(0,(scheduled-current).total_seconds())
                c.execute('INSERT INTO calls(id,grant_id,job_id,operation,started_at,status) VALUES(?,?,?,?,?,?)',
                    (ticket,grant.authorization_id,task_id,operation,scheduled.isoformat(),'reserved'))
            sleeper(delay)
            return ticket
        def finish(ticket,**values):
            with store.connect(write=True) as c:c.execute('UPDATE calls SET ended_at=?,status=?,http_status=?,response_bytes=?,elapsed_seconds=?,diagnostic_json=? WHERE id=?',
                (now(),values['status'],values['http_status'],values['response_bytes'],values['elapsed_seconds'],
                 encoded(values['diagnostic']) if values['diagnostic'] else None,ticket))
            authority=getattr(store,'request_authority',None)
            if grant.authorization_id.startswith('acra_batch_worker_') and authority is not None:
                authority.finish(ticket,values)
        return reserve,finish
    if grant.mode=='discovery':
        reserve,finish=callbacks(None,None)
        client=FilteredDownloadClient(reserve=reserve,finish=finish,session=session,sleeper=sleeper,maximum_requests=1)
        store.discover(client.discover(),synthetic=synthetic)
        return dict(network_requests=client.requests,mode='discovery',downloads=0,datasets=len(store.datasets()))
    if grant.include_discovery:
        previous=[r for r in store.calls() if r['grant_id']==grant.authorization_id and r['operation']=='discovery']
        if previous and previous[0]['status']!='ok':raise ValueError('discovery_requires_new_authorization')
        if not previous:
            reserve,finish=callbacks(None,None)
            client=FilteredDownloadClient(reserve=reserve,finish=finish,session=session,sleeper=sleeper,maximum_requests=1)
            store.discover(client.discover(),synthetic=synthetic)
    for identity in grant.task_ids:
        row=store.job(identity);task=json.loads(row['plan_json'])
        if (grant.mode=='resume' or bound) and row['status'] in {'completed','partial','skip_unchanged'}:
            outcomes.append(dict(task_id=identity,status=row['status'],resume_skipped=True,http_requests=0))
            continue
        if (task['rule_version']!=config.rule_version or task['max_download_bytes']>config.max_download_bytes
            or task['max_records']>config.max_records_per_task or task['code'] not in rules(config,task['ssic_version'])):
            raise ValueError('configuration_changed_replan')
        dataset=store.dataset(task['dataset_id'])
        preflight_disabled=not dataset['enabled'] and identity in admission and dataset['origin']=='official_api'
        if (not dataset['enabled'] and not preflight_disabled and not pinned_scope) or dataset['status'] in {'not_in_latest_catalog','retired'}:
            raise ValueError('dataset_disabled')
        if dataset['synthetic'] and not synthetic:raise ValueError('synthetic_catalog_forbidden')
        token=claim_job(store,identity,grant);reserve,finish=callbacks(identity,token)
        client=FilteredDownloadClient(reserve=reserve,finish=finish,session=session,sleeper=sleeper,
            min_interval=config.min_interval_seconds,dataset_id=task['dataset_id'],side=task['side'],code=task['code'],
            maximum_requests=grant.maximum_requests,maximum_polls=grant.maximum_polls_per_task,
            maximum_bytes=task['max_download_bytes'],live_company_only=live_company_only)
        captured = None
        file_started = False
        try:
            if row['initiated_at'] and sum(c['grant_id']==grant.authorization_id and c['job_id']==identity
                    and c['operation']=='poll_download' for c in store.calls())>=grant.maximum_polls_per_task:
                raise FilteredDownloadError('grant_poll_limit')
            with store.connect(write=True) as c:c.execute('UPDATE datasets SET last_attempted_sync=? WHERE dataset_id=?',(now(),task['dataset_id']))
            schema=initial_schema(store,grant.authorization_id,identity,pinned_scope=pinned_scope) if bound else metadata_schema(store,task,client.metadata())
            if row['resolved_version'] and row['resolved_version']!=schema['source_version']:raise FilteredDownloadError('source_version_changed')
            if task['source_version'] and task['source_version']!=schema['source_version']:raise FilteredDownloadError('source_version_changed_replan')
            if row['initiated_at'] and row['schema_json'] and json.loads(row['schema_json'])!=schema:
                raise FilteredDownloadError('source_version_or_schema_changed')
            task.update(source_version=schema['source_version'],columns=schema['columns'])
            client.body=download_body(side=task['side'],code=task['code'],columns=task['columns'],live_company_only=live_company_only)
            store.set_job(identity,resolved_version=task['source_version'],schema_json=encoded(schema))
            if preflight_disabled:
                store.set_dataset(task['shard'],enabled=True,priority=dataset['priority'])
            if not row['initiated_at']:
                store.set_job(identity,status='initiating')
                client.initiate()
                store.set_job(identity,status='waiting',initiated_at=now(),generation_status='requested')
            url=None
            for _ in range(grant.maximum_polls_per_task):
                url=client.poll()
                store.set_job(identity,generation_status='ready_link_issued' if url else 'pending')
                if url:break
            if not url:
                store.set_job(identity,status='waiting',error_code='poll_limit_not_ready')
                outcomes.append(dict(task_id=identity,status='waiting'));continue
            if pinned_scope:
                from ...worker.acra_metadata import fingerprint_metadata
                try:
                    observed=fingerprint_metadata(client.metadata_bytes(require_json=True),pinned_scope['columns'])
                    original=pinned_scope['pinned_snapshot']
                    keys=('dataset_id','dataset_name','format','managed_by','full_source_schema_sha256','projected_schema_sha256','dataset_version')
                    if (any(observed[key]!=original[key] for key in keys)
                            or observed['timestamps']['lastUpdatedAt']!=original['timestamps']['lastUpdatedAt']):raise ValueError
                except (ValueError,ACRAError):raise FilteredDownloadError('source_version_or_schema_changed') from None
                latest=schema
            else:
                latest=metadata_schema(store,task,client.metadata())
            if bound:record_recheck(store,grant.authorization_id,identity,latest)
            if latest!=schema:raise FilteredDownloadError('source_version_or_schema_changed')
            store.set_job(identity,status='downloading')
            def capture(raw, response):
                nonlocal captured
                if pinned_scope['pilot']==SUCCESSOR_PILOT:
                    from hashlib import sha256
                    from .pinned_csv import CsvRejected, validate_capture_projection
                    try:
                        validate_capture_projection(raw,pinned_scope['columns'],task['max_download_bytes'],
                            task['max_records'],media=response['content_type'],encoding=response['content_encoding'])
                    except CsvRejected as error:
                        error.csv_sha256=sha256(raw).hexdigest()
                        error.rejection['raw_retained']=False
                        raise
                captured = retain_response(store.path, pinned_scope, session.rights, response, raw)
                proof = captured[1]
                try:
                    store.set_job(identity, statistics_json=encoded(dict(csv_sha256=proof['csv_sha256'],
                        file_bytes=proof['file_bytes'], file_response=proof, synthetic=synthetic,
                        candidate_admission='not_validated')))
                except Exception:
                    raise FilteredDownloadError('local_processing_error') from None
            file_started = True
            content=client.download(url, capture=capture if pinned_scope else None)
            owner=store.job(identity)
            if owner['lease_token']!=token:raise FilteredDownloadError('job_lease_lost')
            rights=session.require_bound(store,grant.authorization_id)[1] if pilot else None
            observed_at=datetime.now(timezone.utc)
            if pinned_scope:
                from .batch import ingest_pinned_csv
                context=session.context
                with context.service.store.connect() as worker:
                    usage=[item[0] for item in worker.execute('SELECT id FROM provider_usage WHERE run_id=? ORDER BY id',
                                                              (context.execution_id,))]
                verified, proof = captured
                stats=ingest_pinned_csv(engine,legacy,config,task,verified,observed_at,rights,pinned_scope,usage,
                    evidence=proof,synthetic=synthetic)
                stats['file_response']=proof
                stats['candidate_admission']='validated'
            else:
                stats=ingest_csv(store,engine,legacy,config,task,content,observed_at=observed_at,
                    synthetic=synthetic,live_company_only=live_company_only,observation_rights=rights)
            stats.update(http_requests=client.requests+int(bool(bound) and not pinned_scope),file_bytes=client.download_bytes,source_version=task['source_version'],
                initial_source_version=schema['source_version'],pre_download_source_version=latest['source_version'])
            status='partial' if stats['sample_truncated'] else 'completed'
            store.set_job(identity,status=status,error_code=None,statistics_json=encoded(stats),last_success_at=now())
            with store.connect(write=True) as c:c.execute('UPDATE datasets SET last_successful_sync=? WHERE dataset_id=?',(now(),task['dataset_id']))
            outcomes.append(dict(task_id=identity,status=status,**stats))
        except (FilteredDownloadError,KeyboardInterrupt) as error:
            code='cancelled' if isinstance(error,KeyboardInterrupt) else error.code
            current=store.job(identity)
            diagnostic=getattr(error,'diagnostic',None)
            if current['status']=='downloading' and diagnostic and diagnostic.get('http_status') in {401,403,404}:
                store.set_job(identity,generation_status='file_access_or_link_expiry_unconfirmed')
            state=('budget_exhausted' if code in {'grant_request_limit','grant_poll_limit','task_request_limit'}
                   else 'uncertain_initiation' if current['status']=='initiating'
                   else 'interrupted' if code=='cancelled' else 'failed')
            changes = dict(status=state, error_code=code)
            if pinned_scope and file_started:
                changes['statistics_json'] = encoded(file_rejection(client, captured, code, error))
            store.set_job(identity, **changes)
            outcomes.append(dict(task_id=identity,status=state,error_code=code))
            break
        except Exception:
            changes = dict(status='failed', error_code='local_processing_error')
            if pinned_scope and file_started:
                changes['statistics_json'] = encoded(file_rejection(client, captured, changes['error_code']))
            store.set_job(identity, **changes)
            outcomes.append(dict(task_id=identity,status='failed',error_code='local_processing_error'));break
        finally:
            store.set_job(identity,lease_token=None,lease_expires_at=None)
    calls=[r for r in store.calls() if r['grant_id']==grant.authorization_id]
    return dict(authorization_id=grant.authorization_id,network_requests=sum(r['status']!='reserved' for r in calls),
                reserved_requests=len(calls),maximum_requests=grant.maximum_requests,outcomes=outcomes,
                estimate_cost_usd='0',synthetic=synthetic)
