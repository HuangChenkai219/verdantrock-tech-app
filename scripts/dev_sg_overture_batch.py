"""Native review and existing-host dispatch for a finite Overture group queue."""

from datetime import datetime, timedelta, timezone

import psutil

import d4_workspaces as workspaces
from dev_local_owner import DevLocalOwner
from dev_sg_overture_review import (
    MAX_BYTES, MAX_DECODED_BYTES, MAX_PLACES, MAX_RANGE, MAX_REQUESTS, SINGAPORE_ASSET, SOURCE_DAILY_REQUESTS,
    _daily_use, _scope, _sealed_group_resume, current_permission,
)
from windows_dev import ROOT, get_local_api, validate_local
from dev_acra_c_readiness import safe_listener
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.lead_collection.map_sample import committed_region_groups
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.sg_overture import PlacesLimits
from verdantrock_leads.worker.collection_live import _verified_decision
from verdantrock_leads.worker.contracts import OvertureRangeLimits, WorkerError
from verdantrock_leads.worker.overture_batch import (
    BATCH_ACTION, BATCH_KIND, CHILD_DURATION, DISPATCH_ACTION, DISPATCH_KIND, REVOKE_ACTION, REVOKE_KIND,
    BatchAuthorization, latest_batch, previous_dispatch, read_batch, revoked,
)
from verdantrock_leads.worker.overture_range import (
    PREFIX, NativeRangeApproval, RangeDecision, recover_batch_dispatch, stage_range_review,
)
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


BATCH_LANE_LOCK = 'sg-overture-host-lane.lock'


def _lane_ready(directory):
    try:
        with workspaces.file_lock(directory/BATCH_LANE_LOCK):
            return False
    except workspaces.WorkspaceError as error:
        if str(error)!='workspace_busy':
            raise
        return True


def _execution(worker, operation):
    return stable_id(PREFIX, worker.authority_id, str(operation), 'execution')


def _append_decision(owner, principal, connection, key, kind, action, payload, *, verify=None):
    def save(con, _):
        active = owner._current(con)
        if (not active or active['id'] != principal.employee_id
                or not owner._reusable(con, active, connection, datetime.now(timezone.utc))):
            raise WorkerError('authorization_scope')
        if verify is not None:
            verify(con)
        for event in ('UPDATE', 'DELETE'):
            con.execute(f'''CREATE TRIGGER IF NOT EXISTS {kind}_no_{event.lower()} BEFORE {event} ON objects
                WHEN OLD.kind='{kind}' BEGIN SELECT RAISE(ABORT,'immutable Overture batch decision'); END''')
        row = owner.service._insert(con, kind, principal.employee_id, payload, key)
        return {'id': row['id'], **payload}

    return owner.service._command(principal, key, None, action, None, payload, save, admin=True)


def _application(directory, owner, connection, *, writes):
    app = LeadCollectionService(directory/'leads.sqlite3', directory/'osm_leads.sqlite3',
                                config_dir=ROOT/'config', allow_writes=writes)
    app.overture.permission_source = lambda: current_permission(owner, connection)
    return app


def _facts(owner, connection, worker, info):
    batch, permission, actor = info
    key = str(batch.template.operation_id)
    with owner.service.connect() as con:
        disabled = revoked(con, owner.service, key, actor)
    scope = batch.template.scope
    sealed = batch.template.sealed_plan
    committed = tuple(committed_region_groups(_application(owner.directory,owner,connection,writes=False),
                            scope.scope_hash,sealed.scope_sha256,batch.template.permission_sha256,sealed.footer_sha256))
    children = {_execution(worker, child): child for child in batch.children()}
    with worker.store.connect() as con:
        runs = {row['id']: dict(row) for row in con.execute('''SELECT id,status,external_pending,lease_until FROM worker_runs
            WHERE substr(authorization_id,1,?)=? AND (status IN ('running','queued','needs_reconciliation')
            OR external_pending=1 OR id IN (''' + ','.join('?' for _ in children) + '))',
            (len(PREFIX),PREFIX,*children))}
        campaign_used = con.execute('SELECT count(*) FROM provider_usage WHERE run_id IN ('
                            + ','.join('?' for _ in children) + ')',tuple(children)).fetchone()[0]
    remaining = [group for group in batch.groups if group not in committed]
    state = batch.next_state(committed, utc_used=_daily_use(worker,worker.clock()), campaign_used=campaign_used, now=worker.clock())
    execution = _execution(worker, batch.children()[batch.groups.index(remaining[0])]) if remaining else None
    current = runs.get(execution)
    dispatch_expired = False
    if remaining and (current is None or current['status']=='queued'):
        next_key = str(children[execution])
        with owner.service.connect() as con:
            if con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',(DISPATCH_KIND,next_key)).fetchone():
                payload,_ = previous_dispatch(con,owner.service,next_key)
                dispatch_expired = RangeDecision.model_validate(payload['execution']).valid_until <= worker.clock()
    current_rights = current_permission(owner, connection)
    if disabled:
        state = 'revoked'
    elif state != 'completed':
        if (current_rights is None or current_rights.model_dump(mode='json') != permission
                or scope.scope_hash != _scope(SINGAPORE_ASSET,worker.clock()).scope_hash):
            state = 'source_rights'
        elif any(row['status']=='needs_reconciliation' or row['external_pending'] and row['status']!='running'
                 for row in runs.values()):
            state = 'needs_reconciliation'
        elif any(run_id != execution and row['status'] in {'queued','running'} for run_id,row in runs.items()):
            state = 'source_busy'
        elif current and current['status'] != 'queued':
            state = 'running' if current['status']=='running' else 'interrupted'
        elif dispatch_expired:
            state = 'dispatch_expired'
    public = dict(state=state, committed_groups=list(committed), remaining_groups=remaining, requests=campaign_used,
                  max_requests=batch.total_requests, expires_at=batch.expires_at.isoformat())
    return public, execution, current


def _available(info):
    return info['state'] in {'ready','waiting_quota','running','source_busy'}


def batch_is_active(owner,connection,worker):
    with owner.service.connect() as con:
        prior = latest_batch(con,owner.service)
    return bool(prior and _available(_facts(owner,connection,worker,prior)[0]))


def review_batch(directory, connection, operation, action, dialog, worker, owner, employee, listener):
    with workspaces.file_lock(directory/'sg-overture-review.lock'):
        management = owner.service
        with management.connect() as con:
            prior = latest_batch(con,management)
            previous = con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',
                       (BATCH_KIND if action=='batch-review' else REVOKE_KIND,str(operation))).fetchone()
        status = _facts(owner,connection,worker,prior)[0] if prior else None
        if action == 'batch-status':
            return status or dict(state='no_batch')
        actor = Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])
        if 'SG' not in actor.countries:
            raise WorkerError('authorization_scope')
        health = get_local_api(connection['port'],'/v1/health')['data']
        if health.get('acra_scheduler_host') is not True or action=='batch-review' and not _lane_ready(directory):
            return dict(state='normal_mode_required')
        if previous:
            with management.connect() as con:
                _verified_decision(con,management,BATCH_KIND if action=='batch-review' else REVOKE_KIND,str(operation),
                                   BATCH_ACTION if action=='batch-review' else REVOKE_ACTION)
            return status or dict(state='no_batch')
        if action == 'batch-revoke':
            if not prior or prior[2] != actor.employee_id or status['state'] in {'revoked','completed','expired'}:
                return status or dict(state='no_batch')
            if dialog(None,'撤销本次分组批量授权？停止领取新行组。当前未结算请求及历史回执保留，由账本核对。',
                      'Overture · 撤销批量授权',0x124)!=6:
                return dict(state='cancelled')
            if validate_local(directory)!=connection or safe_listener(connection['port'])!=listener:
                raise WorkerError('authorization_scope')
            _append_decision(owner,actor,connection,str(operation),REVOKE_KIND,REVOKE_ACTION,
                             {'batch_id':str(prior[0].template.operation_id)})
            return dict(state='revoked')
        if status and _available(status):
            return status
        with worker.store.connect() as con:
            if con.execute('''SELECT 1 FROM worker_runs WHERE substr(authorization_id,1,?)=?
                    AND (external_pending=1 OR status IN ('queued','running','needs_reconciliation'))''',
                    (len(PREFIX), PREFIX)).fetchone():
                return dict(state='source_busy')
        permission = current_permission(owner,connection)
        sealed, resume = _sealed_group_resume(worker,owner,connection,permission,SINGAPORE_ASSET)
        if permission is None or not sealed or not resume:
            return dict(state='batch_requires_existing_rights_and_receipts')
        if not resume['remaining']:
            return dict(state='completed',committed_groups=list(resume['committed']),remaining_groups=[])
        limits = tuple(resume['minimum_next'] if index==0 else resume['setup_requests'] + row['requests']
                       for index,row in enumerate(resume['pending_rows']))
        now = worker.clock()
        expiry = min(now + timedelta(days=7), permission.grant.expires_at)
        if expiry < now + CHILD_DURATION:
            return dict(state='source_rights')
        template = RangeDecision(operation_id=operation,owner_id=employee['id'],worker_authority=worker.authority_id,
            target=directory/'leads.sqlite3',scope=_scope(SINGAPORE_ASSET,now),
            permission_sha256=fingerprint(permission.model_dump(mode='json')),
            limits=OvertureRangeLimits(profile='sg_overture_range_v3',max_requests=MAX_REQUESTS,max_bytes=MAX_BYTES,max_records=MAX_PLACES),
            places_limits=PlacesLimits(max_records=MAX_PLACES,max_decoded_bytes=MAX_DECODED_BYTES),
            source_daily_requests=SOURCE_DAILY_REQUESTS,max_range_bytes=MAX_RANGE,
            allow_structural_footer_receive=True,issued_at=now,valid_until=now+CHILD_DURATION,
            excluded_footer_statistics='transient_structure_only',unreviewed_footer_metadata='transient_ignore',
            compact_projection='arrow_dictionary',commit_complete_groups=True,sealed_plan=sealed,
            transport_policy='overture_resume_transport_v1')
        batch = BatchAuthorization(template=template,committed_groups=resume['committed'],requests_by_group=limits,expires_at=expiry)
        details = (f'版本 {SINGAPORE_ASSET.release}，同一资产、强 ETag、页脚摘要及现行权利。'
            f'跳过已有回执的行组，依序处理 {", ".join(map(str,batch.groups))}。'
            f'有效期至 {expiry.strftime("%Y-%m-%d %H:%M UTC")}，累计最多 {batch.total_requests} 次请求，'
            f'每个 UTC 日最多 {SOURCE_DAILY_REQUESTS} 次（含同来源历史占用），额度不足等待下一周期。'
            f'每组最多 14 分钟、{MAX_BYTES//1024**2} MiB、{MAX_PLACES} 个场所，零费用。'
            '只在现有正常模式主窗口运行时领取新组。应用重开继续同一队列。'
            '未知请求保留原账本并停止队列，供人工对账。已有合格回执无需再次下载。'
            '允许仅在内存中解析原页脚结构，不保存禁用字段或原始分段。沿用隔离展示及关联权限。')
        if dialog(None,details,'Overture · 剩余行组有限期授权',0x124)!=6:
            return dict(state='cancelled')
        if (validate_local(directory)!=connection or safe_listener(connection['port'])!=listener
                or not _lane_ready(directory) or current_permission(owner,connection)!=permission
                or worker.clock()+CHILD_DURATION > expiry):
            raise WorkerError('authorization_scope')
        _append_decision(owner,actor,connection,str(operation),BATCH_KIND,BATCH_ACTION,
                         dict(batch=batch.model_dump(mode='json'),permission=permission.model_dump(mode='json')))
        return _facts(owner,connection,worker,(batch,permission.model_dump(mode='json'),actor.employee_id))[0]


def batch_tick(directory, connection, *, allow_dispatch):
    """Use the existing host and dispatch at most the next approved complete group."""
    if not allow_dispatch():
        return
    owner = DevLocalOwner(directory)
    management = owner.service
    worker = WorkerService(directory/'worker.sqlite3')
    with workspaces.file_lock(directory/'sg-overture-review.lock'):
        current = validate_local(directory)
        listener = safe_listener(current['port'])
        if connection!=current or listener[2]!='DEV_LOCAL_NORMAL' or not allow_dispatch():
            return
        with management.connect() as con:
            info = latest_batch(con,management)
        if info is None:
            return
        batch, _, actor = info
        if batch.template.worker_authority != worker.authority_id:
            raise WorkerError('authorization_scope')
        targets = {_execution(worker,child):child for child in batch.children()}
        with worker.store.connect() as con:
            stale = con.execute("SELECT id FROM worker_runs WHERE status='running' AND lease_until<=? AND id IN ("
                                + ','.join('?' for _ in targets) + ')',(worker.clock().timestamp(),*targets)).fetchall()
        for row in stale:
            recover_batch_dispatch(worker,targets[row['id']],expire_queued=False)
        try:
            state, execution, run = _facts(owner,connection,worker,info)
        except ValueError:
            raise WorkerError('authorization_scope') from None
        if run and state['state'] in {'expired','revoked','dispatch_expired'}:
            recover_batch_dispatch(worker,targets[execution],expire_queued=True)
        if state['state']!='ready' or psutil.virtual_memory().available < 4*MAX_DECODED_BYTES:
            return
        owner_row = owner.require_existing(connection)
        principal = Principal(employee_id=owner_row['id'], role='admin', countries=owner_row['value']['countries'])
        if actor != principal.employee_id or 'SG' not in principal.countries:
            raise WorkerError('authorization_scope')
        group = state['remaining_groups'][0]
        decision = batch.decision(group,worker.clock())
        key = str(decision.operation_id)
        with management.connect() as con:
            if con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',(DISPATCH_KIND,key)).fetchone():
                previous,_ = previous_dispatch(con,management,key)
                decision = RangeDecision.model_validate(previous['execution'])
                if decision.valid_until <= worker.clock():
                    if run is not None:
                        recover_batch_dispatch(worker,decision.operation_id,expire_queued=True)
                    return
            else:
                previous = None
        if previous is None:
            _append_decision(owner,principal,connection,key,DISPATCH_KIND,DISPATCH_ACTION,
                dict(batch_id=str(batch.template.operation_id),execution=decision.review_payload()))
        if not allow_dispatch():
            return
        execution = stage_range_review(worker,_application(directory,owner,connection,writes=True),decision,
                                       NativeRangeApproval(owner,connection))
    if allow_dispatch():
        Worker(worker,lease_seconds=90).run_once(execution_id=execution)
