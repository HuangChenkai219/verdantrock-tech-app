"""Unified DEV_LOCAL host for scoped collection automation."""
from datetime import datetime
from threading import Event, Thread
from uuid import UUID

import d4_workspaces as workspaces
from dev_acra_c_readiness import idle_or_safe_start
from dev_acra_c_review import actual_stores, read_db
from dev_acra_collection import _dispatch
from dev_local_owner import DevLocalOwner
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.b2b_sources.acra.batch import BatchStore
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry, RightsError
from verdantrock_leads.lead_collection.contracts import stable_id
from verdantrock_leads.worker.acra_automation_schedule import AcraAutomationSchedule, evaluate_schedule
from verdantrock_leads.worker.acra_quota import AcraCQuota, require_source_available, source_cooldown
from verdantrock_leads.worker.acra_standing import (
    StandingScope, configuration, configure, derive_batch, review, standing,
)
from verdantrock_leads.worker.collection_live import (
    approve_collection_rights, collection_terms, last_batch, standing_datasets, summary,
)
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.service import WorkerService
from windows_dev import artifact_path, check_artifact, existing_dev_window, validate_local


def _targets(directory, connection, *, background=False, check_region=True):
    from dev_acra_c_rights import require_local_target

    owner=DevLocalOwner(directory)
    stores=actual_stores(directory,connection,background=background)
    registry=RightsRegistry(owner.service,stores['rights_registry'].binding)
    if check_region:
        require_local_target(registry.binding)
    worker=WorkerService(directory/'worker.sqlite3')
    return owner,stores,registry,worker


def _dispatch_batch(worker,registry,stores,draft,employee):
    def next_child():
        delegation=draft['delegation']
        if delegation['trigger']=='manual':
            return True
        config=configuration(registry)
        return bool(config and config['settings']['enabled'] and config['revision']==delegation['schedule_revision'])

    return _dispatch(worker,registry,stores,draft,employee,None,CandidateStore(stores['candidate']),allow_next=next_child)


def _start(directory,connection,operation,shards,records,*,mode,settings_revision=None):
    background=mode=='schedule'
    with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'),idle_or_safe_start(directory,connection,background=background):
        _,stores,registry,worker=_targets(directory,connection,background=background)
        prior=last_batch(registry)
        progress=summary(registry,worker,CandidateStore(stores['candidate']))
        if prior and prior[0]['batch_id']==str(operation):
            if (mode=='schedule' and progress['state']=='running' and
                    all(row['status']!='running' for row in progress['children'])):
                return _dispatch_batch(worker,registry,stores,*prior)
            return progress
        if progress and progress['state'] in {'running','paused','pausing','stopping','needs_reconciliation'}:
            raise WorkerError('unsafe_resume')
        with read_db(worker.path) as con:
            require_source_available(con,registry.clock())
            if progress and progress['state']=='source_blocked':
                failures={row['execution_id'] for row in progress['children'] if row['error']}
                if not source_cooldown(con) or not failures or any(not con.execute(
                    "SELECT 1 FROM worker_provider_calls WHERE run_id=? AND http_status=429 AND acknowledged=1",
                    (execution,)).fetchone() for execution in failures):
                    raise WorkerError('unsafe_resume')
            if unfinished_execution(con):
                raise WorkerError('unsafe_resume')
            used=AcraCQuota(30).day_usage(con,registry.clock())[0]
        _,employee=standing(registry)
        seal=ObservedStoreSeal(registry.binding,describe(stores['candidate'],stores['protocol'],registry.binding['candidate_authority']))
        draft,excluded=derive_batch(registry,seal,operation,shards,records=records,used=used,mode=mode,
                                   schedule_revision=settings_revision)
        if draft is None:
            return dict(state='excluded',excluded=excluded)
        return _dispatch_batch(worker,registry,stores,draft,employee)


def native_action(directory,connection,args,dialog):
    owner,stores,registry,worker=_targets(directory,connection)
    employee=owner.require_existing(connection)
    actor=Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])

    def verify(con):
        current=owner._current(con)
        return current if owner._reusable(con,current,connection,registry.clock()) else None

    action=args.acra_automation
    operation=str(args.automation_operation)
    shards=args.collection_shard or []
    if action=='manual':
        return _start(directory,connection,args.automation_operation,shards,args.collection_records,mode='manual')
    if action=='approve-sources':
        datasets=tuple(row for row in standing_datasets() if row.shard in shards and row.shard!='C')
        if not datasets or len(datasets)!=len(shards):
            raise WorkerError('authorization_scope')
        content='\n'.join(f'{row.shard} · {row.dataset_id}' for row in datasets)
        if dialog(None,f'{content}\n批准这些数据集的中国本机隔离使用权？仅原九字段、Primary SSIC 23951、'
                  'Local Company、Live Company、原留存规则。后续执行仍须常设授权。',
                  'ACRA · 数据集权利',0x124)!=6:
            return dict(state='cancelled')
        with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'),idle_or_safe_start(directory,connection):
            owner._backup()
            pending=[]
            for row in datasets:
                try:
                    registry.for_dataset(row).require()
                except RightsError:
                    pending.append(row)
            if pending:
                approve_collection_rights(registry,actor,operation,collection_terms(),pending,
                                          verify_owner=verify,standing_scope=True)
            protocol=BatchStore(stores['protocol'])
            installed={row['dataset_id'] for row in protocol.datasets()}
            missing=[row.model_dump() for row in datasets if row.dataset_id not in installed]
            if missing:
                protocol.import_catalog(missing,source='official_page')
        return dict(state='approved')
    if action=='configure':
        settings=AcraAutomationSchedule(enabled=args.auto_enabled,local_time=args.auto_time,timezone=args.auto_timezone,
                                       missed_policy=args.auto_missed,shards=shards,background=getattr(args,'auto_background',False))
        if settings.enabled and dialog(None,
            f'允许在{"关闭窗口后继续后台运行" if settings.background else "主窗口运行期间"}，于 '
            f'{settings.timezone} 每日 {settings.local_time} 自动采集 {"、".join(shards)}？'
            '\n以当前常设授权、逐数据集权利、30 次内部共享日额度和零费用为限。可随时关闭。',
            'ACRA · 自动采集启用',0x124)!=6:
            return dict(state='cancelled')
        configure(registry,actor,operation,settings,verify_owner=verify)
        return dict(state='configured')
    if action=='close-unresolved':
        from verdantrock_leads.worker.acra_reconciliation import close_unresolved, preview_closure

        batch=str(args.batch_id)
        execution=str(args.automation_execution)
        with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'),idle_or_safe_start(directory,connection):
            proof=preview_closure(registry,worker,batch,execution)
            if dialog(None,'终结这一条待对账执行？原结果保留为未知，原请求预算及诊断保留，原请求不会重发。',
                      'ACRA · 定向对账',0x124)!=6:
                return dict(state='cancelled')
            return close_unresolved(registry,worker,actor,operation,batch,execution,proof['revision'],verify_owner=verify)
    scope=StandingScope(shards=shards) if action=='approve' else None
    if action=='approve':
        for shard in shards:
            if shard=='Others':
                with read_db(worker.path) as con:
                    if unfinished_execution(con):
                        raise WorkerError('unsafe_resume')
    notice=('撤销常设执行权威？系统暂停后续请求，原任务、预算、数据权利及历史保留。' if action=='revoke' else
            f'{"、".join(shards)}，Primary SSIC 23951、Local Company、Live Company、原九字段。\n'
            '当前中国本机隔离库。允许手动操作、每日最多一个自动时段，30 次内部共享日额度，'
            '每子任务最多 5 次 API 和 1 次文件 GET、20 条、2 MiB、并发 1、零费用。'
            '已收到 502、503 或 504 的前置 Metadata 最多重试一次，占用一个 Poll 名额。\n'
            '批准自签发最多 30 日，遇权利到期提前结束，可随时撤销。授权与自动开关独立。')
    if dialog(None,notice,'ACRA · 常设执行授权',0x124)!=6:
        return dict(state='cancelled')
    owner._backup()
    result=review(registry,actor,operation,scope,verify_owner=verify,revoked=action=='revoke')
    return dict(state='revoked' if result['revoked'] else 'approved')


def scheduled_tick(directory,connection):
    _,_,registry,_=_targets(directory,connection,background=True,check_region=False)
    config=configuration(registry)
    if not config or not config['settings']['enabled']:
        return
    settings=AcraAutomationSchedule.model_validate(config['settings'])
    opened=datetime.fromisoformat(config['activated_at'])
    cursor=evaluate_schedule(settings,now=opened,next_run_at=None).next_run_at
    due=evaluate_schedule(settings,now=registry.clock(),next_run_at=cursor)
    if due.occurrence_key:
        operation=UUID(stable_id('acra-standing-daily',registry.binding['workspace_id'],due.occurrence_key))
        _start(directory,connection,operation,settings.shards,20,mode='schedule',settings_revision=config['revision'])


def background_enabled(directory, connection):
    _,_,registry,_=_targets(directory,connection,background=True,check_region=False)
    config=configuration(registry)
    if not config or not config['settings']['enabled'] or not config['settings']['background']:
        return False
    grant,_=standing(registry)
    return grant['revision']==config['grant_revision'] and grant['scope']['automatic']


def window_scheduler(directory, connection, launch_window):
    """Use the existing launcher lifetime and exact-ID Worker, leaving SAFE_START opt-out intact."""
    stop=Event()

    def run():
        while not stop.wait(5):
            try:
                scheduled_tick(directory,validate_local(directory))
            except (ApiError,WorkerError,workspaces.WorkspaceError,ValueError,OSError):
                # Durable execution and access status are displayed by the existing API.
                continue

    scheduler=Thread(target=run,name='acra-standing-scheduler')
    scheduler.start()
    try:
        result=launch_window()
        executable=artifact_path(check_artifact())
        while not stop.wait(1):
            if existing_dev_window(directory,executable):
                continue
            try:
                if not background_enabled(directory,validate_local(directory)):
                    break
            except (WorkerError,RightsError,workspaces.WorkspaceError,ValueError,OSError):
                break
        return result
    finally:
        stop.set()
        scheduler.join()
