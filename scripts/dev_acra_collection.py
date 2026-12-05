"""DEV_LOCAL native host for the bounded ACRA collection pilot."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import d4_workspaces as workspaces
from dev_acra_c_review import actual_stores, read_db
from dev_acra_c_readiness import idle_or_safe_start
from dev_local_owner import DevLocalOwner
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from verdantrock_leads.b2b_sources.acra.observed_binding import COLUMNS
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError, RightsRegistry
from verdantrock_leads.storage import make_engine
from verdantrock_leads.worker.acra_provider import ProviderRegistry
from verdantrock_leads.worker.acra_quota import AcraCQuota
from verdantrock_leads.worker.collection_live import (
    CollectionLiveApproval, append_policy, approve_batch, approve_collection_rights,
    change_batch_state, collection_terms, draft_batch, last_batch, pilot_datasets, policy, summary,
)
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.contracts import WorkerError
from windows_dev import ROOT, validate_local


def review_text(datasets, records, before, maximum, used):
    scope='\n'.join(f'{dataset.shard} · {dataset.dataset_id}' for dataset in datasets)
    fields='、'.join(COLUMNS)
    return (
        'ACRA / data.gov.sg · 新加坡集合 2 · Singapore Open Data Licence 1.0\n'
        f'{scope}\nPrimary SSIC 23951 · Local Company · Live Company\n'
        f'固定字段：{fields}\n\n'
        '仅中国 DEV_LOCAL 本机处理和存储，无云同步、远程备份或外部处理。用途为内部线索发现、研究和人工复核。'
        '原 CSV 最长 72 小时，Metadata、候选及复核原因 30 日，最小审计 365 日。审阅有效期最多 90 日。'
        '逐分片权利可撤销，超出批准投影、内容疑义和 Schema 漂移将停止对应子任务。\n\n'
        f'内部 UTC 日预算 {before} → {maximum}，已预留 {used} 次。'
        f'本批总上限 {len(datasets)*6} 次，每分片 5 API 与 1 文件 GET，最大 2 MiB 和 {records} 条。'
        '串行，每次请求至少间隔 13 秒。0 重试、0 费用。发现限流或未决发送时暂停后续来源请求。\n'
        'Metadata 发现计入本批额度。结果只进入实际隔离候选库，保留 ACRA 署名，不写正式库或 CRM。'
        '\n\n是否批准这些数据集权利、内部预算和本次真实批次？'
    )


def run_batch(directory, connection, args, *, dialog):
    """The fixed native host owns the batch; the renderer supplies only selections."""
    from dev_acra_c_rights import require_local_target

    owner=DevLocalOwner(directory)
    employee=owner.require_existing(connection)
    actor=Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])
    stores=actual_stores(directory,connection)
    registry=RightsRegistry(owner.service,stores['rights_registry'].binding)
    candidates=CandidateStore(stores['candidate'])
    worker=WorkerService(directory/'worker.sqlite3')

    def verify_session(con,now):
        return owner._reusable(con,owner._current(con),connection,now)

    def verify(con):
        return owner._current(con) if verify_session(con,registry.clock()) else None

    command=args.collection_batch
    if command in {'pause','resume','stop'}:
        previous=last_batch(registry)
        if not previous or previous[0]['batch_id']!=str(args.batch_id):
            raise WorkerError('authorization_scope')
        if command=='resume' and previous[0].get('delegation',{}).get('trigger')=='schedule':
            from verdantrock_leads.worker.acra_standing import configuration

            config=configuration(registry)
            if (not config or not config['settings']['enabled']
                    or config['revision']!=previous[0]['delegation']['schedule_revision']):
                raise WorkerError('plan_paused')
        change_batch_state(registry,actor,str(args.batch_control_id),str(args.batch_id),
                           {'pause':'paused','resume':'running','stop':'stopped'}[command],verify_owner=verify)
        if command!='resume':
            return dict(state=command,batch=summary(registry,worker,candidates))

    with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'), idle_or_safe_start(directory,connection):
        require_local_target(registry.binding)
        if command=='resume':
            draft,employee_id=last_batch(registry)
            if str(args.batch_id)!=draft['batch_id'] or employee_id!=employee['id']:
                raise WorkerError('authorization_scope')
        else:
            prior=summary(registry,worker,candidates)
            if prior and prior['state'] in {'running','waiting_budget','paused','source_blocked','needs_reconciliation'}:
                raise WorkerError('unsafe_resume')
            if (not args.collection_shard or len(set(args.collection_shard))!=len(args.collection_shard)
                    or not 1<=args.collection_records<=20):
                raise WorkerError('authorization_scope')
            profiles=tuple(row for row in pilot_datasets() if row.shard in args.collection_shard)
            if len(profiles)!=len(args.collection_shard):
                raise WorkerError('authorization_scope')
            now=datetime.now(timezone.utc)
            before=policy(registry)
            maximum=args.collection_daily
            with read_db(directory/'worker.sqlite3') as con:
                used,_=AcraCQuota(before).day_usage(con,now)
                if unfinished_execution(con):
                    raise WorkerError('unsafe_resume')
            if maximum-used<len(profiles)*6:
                raise WorkerError('request_budget')
            notice=review_text(profiles,args.collection_records,before,maximum,used)
            if dialog(None,notice,'ACRA · 多分片真实采集',0x124)!=6:
                return dict(state='cancelled')
            require_local_target(registry.binding)
            current=actual_stores(directory,validate_local(directory))
            if current['rights_registry'].binding!=registry.binding:
                raise WorkerError('authorization_scope')
            owner.require_existing(connection)
            owner._backup()
            pending=[]
            for dataset in profiles:
                try:
                    revision=registry.for_dataset(dataset).require()
                    if revision.terms!=collection_terms():
                        raise RightsError('source_rights')
                except RightsError:
                    pending.append(dataset)
            if pending:
                approve_collection_rights(registry,actor,str(uuid4()),collection_terms(),pending,verify_owner=verify)
            if maximum!=before:
                append_policy(registry,actor,str(uuid4()),verify_owner=verify,maximum=maximum)
            protocol=BatchStore(stores['protocol'])
            installed={row['dataset_id'] for row in protocol.datasets()}
            added=[row.model_dump() for row in profiles if row.dataset_id not in installed]
            seal_value=describe(stores['candidate'],stores['protocol'],registry.binding['candidate_authority'])
            if added:
                protocol.import_catalog(added,source='official_page')
            seal=ObservedStoreSeal(registry.binding,seal_value)
            with read_db(directory/'worker.sqlite3') as con:
                used,_=AcraCQuota(maximum).day_usage(con,registry.clock())
            draft=draft_batch(registry,seal,maximum_records=args.collection_records,
                              dataset_ids=[item.dataset_id for item in profiles],requests_already_reserved=used)
            approve_batch(registry,actor,draft,verify_owner=verify)
        result=_dispatch(worker,registry,stores,draft,employee['id'],verify_session,candidates)
        return dict(state=result['state'],batch=result)


def _dispatch(worker, registry, stores, draft, employee, verify_session, candidates, *, allow_next=lambda:True):
    seal=ObservedStoreSeal(registry.binding,draft['seal'])
    protocol=BatchStore(stores['protocol'])
    engine=make_engine('sqlite:///'+Path(stores['candidate']).as_posix())
    try:
        for child in draft['children']:
            progress=summary(registry,worker,candidates)
            if progress['state']!='running' or not allow_next():
                break
            state=next(row for row in progress['children'] if row['execution_id']==child['execution'])
            if state['status']!='queued':
                continue
            try:
                approval=CollectionLiveApproval(registry,employee,draft,child,verify_session)
                worker.provider_registry=ProviderRegistry.for_acra_c_pilot(protocol,engine,
                    load_acra(ROOT/'config'),load_batch_config(ROOT/'config'),approval)
                worker.provider_registry.adapter.observed_store_seal=seal
                execution=approval.stage(worker,draft,child)
                if not allow_next():
                    break
                Worker(worker,lease_seconds=90).run_once(execution_id=execution)
            except (WorkerError,RightsError) as error:
                progress=summary(registry,worker,candidates)
                if progress['state']=='waiting_budget':
                    return progress
                return progress | dict(state='blocked',error=getattr(error,'code',str(error)))
    finally:
        engine.dispose()
    return summary(registry,worker,candidates)
