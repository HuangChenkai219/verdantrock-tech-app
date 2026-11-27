"""Attended single execution of the already-pinned DEV_LOCAL ACRA C pilot."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import d4_workspaces as workspaces
from dev_acra_c_metadata import AUDITS, DATASET_ID, EXECUTION, PLAN, SCOPE_SHA, metadata_path
from dev_acra_c_readiness import (ROOT, OWNER_ID, audit_receipt, idle_or_safe_start, locked_metadata,
    native_dialog, prepared_scope, load_successor, require_successor_plan)
from dev_local_owner import DevLocalOwner
from windows_dev import check_artifact, local_workspace, validate_local
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config, signature
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.pinned_csv_evidence import maintain_directory
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.storage import make_engine
from verdantrock_leads.worker.acra_metadata import fingerprint_metadata
from verdantrock_leads.worker.acra_pilot import DOWNLOAD_COMMAND, LIVE_ACRA_C_ENABLED, PinnedPilotAuthority
from verdantrock_leads.worker.acra_provider import ProviderRegistry
from verdantrock_leads.worker.contracts import AcraCDownloadAuthorization
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


PIN = {
    'snapshot_id':'b3fa1c06-c09f-569b-9b4b-ae976a3ca739',
    'full_source_schema_sha256':'9d92879397829b2531f8dbbf7e1c27693018cddc335a99a0182ed7c805c1d5d9',
    'projected_schema_sha256':'f6c64019fb87db079c76e36f245bf2fcc4c712dd0294e60482cbe894c227fb29',
    'raw_metadata_sha256':'d49456818afb6a6a7ec64776c3923cd2d6cb9adae8acae5f9ecedb9b22b16e81',
}
BINDING = 'b565702dce38d367dad4135d58f6a268eda66cfe330f5017e5345b995c3dd193'
DISCOVERY_EVIDENCE=ROOT/'docs/oss/evidence/oss_01_5_024'


def preflight(owner, worker, connection, scope):
    employee=owner.require_existing(connection)
    previous=audit_receipt(owner,scope)
    snapshot=locked_metadata(owner,scope)
    if (LIVE_ACRA_C_ENABLED or employee['id']!=OWNER_ID or fingerprint(scope)!=SCOPE_SHA
            or (scope['plan_id'],scope['execution_id'],scope['dataset_id'],scope['worker_authority_id'])!=(PLAN,EXECUTION,DATASET_ID,worker.authority_id)
            or {item['action']:item['audit_id'] for item in previous['decisions']}!=AUDITS
            or datetime.fromisoformat(scope['retention_until'])<=datetime.now(timezone.utc)
            or not snapshot or signature(snapshot)!=BINDING or any(snapshot[k]!=v for k,v in PIN.items())):
        raise ValueError('acra_live_scope_or_snapshot_mismatch')
    raw=(DISCOVERY_EVIDENCE/'raw-metadata-response.json').read_bytes()
    parsed=fingerprint_metadata(raw,scope['columns'])
    if any(parsed[k]!=v for k,v in PIN.items() if k!='snapshot_id') or [f['position'] for f in parsed['fields']]!=[0,2,3,7,8,21,22,24,25]:
        raise ValueError('acra_live_raw_snapshot_mismatch')
    prior=json.loads((DISCOVERY_EVIDENCE/'metadata-request-ledger.json').read_bytes())
    with owner.service.connect() as con:
        row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,prior['grant']['operation_id'])).fetchone()
    if (not row or json.loads(row[0])!=prior['grant'] or prior['grant']['grant_id']!=snapshot['grant_id']
            or datetime.fromisoformat(prior['grant']['valid_until'])>datetime.now(timezone.utc)):
        raise ValueError('acra_live_prior_metadata_receipt')
    with worker.store.connect() as con:
        usage=con.execute('SELECT id,operation,sku,status,cost_microusd FROM provider_usage WHERE run_id=?',(EXECUTION,)).fetchall()
        if ([tuple(r) for r in usage]!=[(snapshot['usage_ledger_call_id'],'acra_c_metadata_discovery','acra_free_api','ok',0)]
                or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?',(EXECUTION,PLAN)).fetchone()):
            raise ValueError('acra_live_budget_or_existing_run')
    plan=worker.plan(PLAN)
    if plan['enabled'] or plan['authorization_id'] is not None or plan['scope_hash']!=scope['worker_scope_hash']:
        raise ValueError('acra_live_plan_state')
    return snapshot


def successor_preflight(owner, worker, connection, scope):
    require_successor_plan(owner,scope)
    if (LIVE_ACRA_C_ENABLED or owner.require_existing(connection)['id']!=OWNER_ID
            or audit_receipt(owner,scope)['status']!='OWNER_SCOPE_APPROVED'
            or datetime.fromisoformat(scope['retention_until'])<=datetime.now(timezone.utc)):
        raise ValueError('acra_live_scope_or_snapshot_mismatch')
    snapshot=locked_metadata(owner,scope)
    execution=scope['execution_id']
    if not snapshot or snapshot['execution_id']!=execution or snapshot['api_budget_remaining']!=4:
        raise ValueError('acra_successor_metadata_required')
    parsed=fingerprint_metadata(metadata_path(owner.directory,scope).read_bytes(),scope['columns'])
    if any(snapshot[key]!=value for key,value in parsed.items()):
        raise ValueError('acra_live_raw_snapshot_mismatch')
    operation=stable_id('acra-c-metadata-owner-operation',scope['plan_id'],fingerprint(scope))
    with owner.service.connect() as con:
        row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,operation)).fetchone()
        grant=json.loads(row[0]) if row else {}
        if (grant.get('execution_id')!=execution or grant.get('grant_id')!=snapshot['grant_id']
                or grant.get('scope_sha256')!=fingerprint(scope) or grant.get('request_count')!=1
                or not con.execute("SELECT 1 FROM audit WHERE actor=? AND target=? AND action='acra_c_metadata_discovery' AND result='success'",
                                   (OWNER_ID,grant.get('id'))).fetchone()):
            raise ValueError('acra_live_prior_metadata_receipt')
    with worker.store.connect() as con:
        usage=con.execute('SELECT id,operation,sku,status,cost_microusd FROM provider_usage WHERE run_id=?',(execution,)).fetchall()
        if ([tuple(row) for row in usage]!=[(snapshot['usage_ledger_call_id'],'acra_c_metadata_discovery','acra_free_api','ok',0)]
                or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?',(execution,scope['plan_id'])).fetchone()):
            raise ValueError('acra_live_budget_or_existing_run')
    return snapshot


def main():
    args=sys.argv[1:]
    preview_only=bool(args and args[0]=='--preflight')
    if preview_only:args=args[1:]
    successor=len(args)==2 and args[0]=='--proposal'
    if args and not successor:raise ValueError('acra_live_invalid_mode')
    check_artifact()
    directory=local_workspace(create=False); connection=validate_local(directory)
    owner=DevLocalOwner(directory,read_only=preview_only)
    scope=load_successor(owner,connection,args[1]) if successor else prepared_scope(owner,connection)
    worker=WorkerService(directory/'worker.sqlite3')
    gate=successor_preflight if successor else preflight
    snapshot=gate(owner,worker,connection,scope)
    plan,execution,scope_hash,binding=scope['plan_id'],scope['execution_id'],fingerprint(scope),signature(snapshot)
    operation=stable_id('acra-c-pinned-download-owner-operation',plan,scope_hash,binding)
    payload=dict(plan_id=plan,execution_id=execution,scope_sha256=scope_hash,snapshot_id=snapshot['snapshot_id'],
                 binding_sha256=binding,retention_until=scope['retention_until'],
                 requests={'initiate_download':1,'poll_download':2,'metadata':1,'download_file':1})
    if preview_only:
        print(json.dumps(dict(preflight='PASS',scope=payload,history_usage_id=snapshot['usage_ledger_call_id'],remaining_api=4)))
        return
    with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'), idle_or_safe_start(directory,connection):
        maintenance=maintain_directory(scope['protocol_path'],execution_id=execution)
        print(json.dumps(dict(event='acra_c_evidence_maintenance',**maintenance)),flush=True)
        with owner.service.connect() as con:
            if con.execute('SELECT 1 FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,operation)).fetchone():
                raise ValueError('acra_live_execution_already_authorized')
        if native_dialog('批准一次 ACRA C 真实 Filtered Download',
                f'仅新加坡 ACRA C 分片 · 固定快照 {snapshot["snapshot_id"]}\n计划 {plan}\n'
                '9 个登记字段 · Primary SSIC 23951 · Local Company · Live Company\n'
                '剩余：Initiate 1、Poll 2、Metadata 复核 1、文件 GET 1。间隔至少 13 秒，零重试。\n'
                f'最多 2 MiB、20 行，仅候选和人工复核。留存截止 {scope["retention_until"]}。\n'
                '无正式企业或 CRM 写入，无全局调度。版本、结构或筛选不符即停止。\n\n是否批准这一次真实执行？',0x124)!=6:
            print(json.dumps({'event':'owner_cancelled'}));return
        gate(owner,worker,connection,scope)
        employee=owner.require_existing(connection)
        actor=Principal(employee_id=OWNER_ID,role='admin',countries=employee['value']['countries'])
        authority=PinnedPilotAuthority(owner.service,OWNER_ID,scope['operation_id'],operation)
        def approve(con,_):
            issued=datetime.now(timezone.utc)
            if not owner._reusable(con,owner._current(con),connection,issued):raise ValueError('acra_live_owner_session')
            value=dict(payload=payload,authorization_id=authority.grant_id,issued_at=issued.isoformat(),
                       valid_until=(issued+timedelta(minutes=10)).isoformat())
            item=owner.service._insert(con,'acra_c_pinned_download_grant',OWNER_ID,value,natural=operation)
            return dict(value,id=item['id'])
        decision=owner.service._command(actor,operation,None,DOWNLOAD_COMMAND,None,payload,approve,admin=True)
        print(json.dumps({'event':'owner_grant_committed','operation_id':operation,'decision':decision}),flush=True)
        engine=make_engine('sqlite:///'+Path(scope['candidate_path']).as_posix())
        try:
            registry=ProviderRegistry.for_acra_c_pilot(BatchStore(scope['protocol_path']),engine,load_acra(ROOT/'config'),
                load_batch_config(ROOT/'config'),authority)
            worker.provider_registry=registry
            grant=AcraCDownloadAuthorization(authorization_id=authority.grant_id,authority_id=worker.authority_id,
                scope_hash=scope['worker_scope_hash'],valid_from=decision['issued_at'],valid_until=decision['valid_until'],
                license_version=registry.adapter.permission_version,version_policy='pinned',pinned_version=binding,
                actor=OWNER_ID,reference='Attended DEV_LOCAL C pilot scoped to already-reserved metadata budget')
            worker.stage_pinned_acra_download(plan,execution,grant)
            ran=Worker(worker).run_once(execution_id=execution)
            state=worker.run(execution)
            print(json.dumps(dict(event='directed_run_finished',ran=ran,status=state['status'],
                                  error=state['error_code'],receipt=state['receipt']),ensure_ascii=False),flush=True)
        finally:engine.dispose()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps(dict(event='stopped',error_type=type(error).__name__,
            error=getattr(error,'code',None) or (str(error) if isinstance(error,ValueError) else None),
            maintenance=getattr(error,'receipt',None))),flush=True)
        sys.exit(2)
