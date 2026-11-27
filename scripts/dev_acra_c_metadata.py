"""Attended DEV_LOCAL authority for the single C pilot metadata request."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys

from dev_acra_c_readiness import (ROOT, OWNER_ID, audit_receipt, native_dialog, prepared_scope,
                                  require_prepared, idle_or_safe_start, store_paths, load_successor,
                                  require_successor_plan, require_successor_quota)
import d4_workspaces as workspaces
from dev_local_owner import DevLocalOwner
from windows_dev import check_artifact, local_workspace, validate_local
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.worker.acra_metadata import DATASET_ID, ENDPOINT, OPERATION, discover, lock_metadata_snapshot
from verdantrock_leads.worker.acra_pilot import LIVE_ACRA_C_ENABLED, LIMITS
from verdantrock_leads.worker.service import WorkerService


PLAN = '77954473-28b2-5b8d-8875-dbf16b5157aa'
EXECUTION = '71b00958-bef4-5a08-b557-600c55e11631'
SCOPE_SHA = 'ec937f7d0699fa006d327c8e8cd31645fa2b2adedf3de43524209a10e9546a19'
AUDITS = {'source_rights':43,'data_scope':44,'execution':45}


def metadata_path(directory, scope):
    return workspaces.safe_path(directory / ('acra-c-metadata-'+scope['execution_id']+'.json'))


def main():
    args = sys.argv[1:]
    successor = len(args)==2 and args[0]=='--proposal'
    if args not in ([],['--reconcile-saved']) and not successor:
        raise ValueError('metadata_unknown_operation')
    check_artifact()
    directory=local_workspace(create=False)
    connection=validate_local(directory)
    owner=DevLocalOwner(directory)
    worker=WorkerService(directory/'worker.sqlite3')
    scope=load_successor(owner,connection,args[1]) if successor else prepared_scope(owner,connection)
    plan,execution,scope_hash = (scope['plan_id'],scope['execution_id'],fingerprint(scope)) if successor else (PLAN,EXECUTION,SCOPE_SHA)
    operation_id=stable_id('acra-c-metadata-owner-operation',plan,scope_hash)
    payload=dict(plan_id=plan,execution_id=execution,scope_sha256=scope_hash,dataset_id=DATASET_ID,
        endpoint=ENDPOINT,method='GET',request_count=1,retries=0,initiate=False,poll=False,csv=False,
        enterprise_data=False,candidate_write=False,crm_write=False,owner_uuid=OWNER_ID)
    if successor:
        payload['require_dataset_version']=True

    def scope_gate():
        employee=owner.require_existing(connection)
        current=load_successor(owner,connection,args[1]) if successor else prepared_scope(owner,connection)
        receipt=audit_receipt(owner,current)
        if (LIVE_ACRA_C_ENABLED or employee['id']!=OWNER_ID or fingerprint(current)!=scope_hash
                or current['plan_id']!=plan or current['execution_id']!=execution or current['dataset_id']!=DATASET_ID
                or current['worker_authority_id']!=worker.authority_id or current['limits']!=LIMITS
                or receipt['status']!='OWNER_SCOPE_APPROVED'
                or not successor and {x['action']:x['audit_id'] for x in receipt['decisions']}!=AUDITS
                or datetime.fromisoformat(current['retention_until'])<=datetime.now(timezone.utc)):
            raise ValueError('metadata_owner_pilot_binding')
        if successor:
            require_successor_plan(owner,current)
        return employee

    employee=scope_gate()
    target=metadata_path(directory,scope) if successor else ROOT/'data'/'test_tmp'/'oss01524'/'raw-metadata-response.json'
    if args==['--reconcile-saved']:
        events=[json.loads(line) for line in (target.parent/'native-output.jsonl').read_text(encoding='utf-8').splitlines()]
        approval, attempt=events
        grant=approval['grant']
        raw=target.read_bytes()
        if (approval['event']!='metadata_grant_committed' or attempt['event']!='metadata_attempt_finished'
                or attempt['http_status']!=200 or attempt['real_get_attempts']!=1
                or attempt['error']!='metadata_projected_types_missing'
                or grant['operation_id']!=operation_id or fingerprint(scope)!=grant['scope_sha256']
                or hashlib.sha256(raw).hexdigest()!=attempt['raw_metadata_sha256']):
            raise ValueError('metadata_saved_receipt_binding')
        with owner.service.connect() as con:
            entry=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,operation_id)).fetchone()
            audit=con.execute('SELECT actor,target,action,result FROM audit WHERE id=?',(approval['audit_id'],)).fetchone()
            if (not entry or json.loads(entry[0])!=grant or not audit
                    or tuple(audit)!=(OWNER_ID,grant['id'],OPERATION,'success')):
                raise ValueError('metadata_owner_receipt_binding')
        with worker.store.connect() as con:
            attempts=con.execute('SELECT id,operation,status,cost_microusd FROM provider_usage WHERE provider=? AND run_id=?',
                                 ('sg_acra',EXECUTION)).fetchall()
        if [tuple(r) for r in attempts]!=[(attempt['usage_id'],OPERATION,'ok',0)]:
            raise ValueError('metadata_usage_receipt_binding')
        _,protocol=store_paths(directory)
        snapshot,binding=lock_metadata_snapshot(BatchStore(protocol),scope,grant['grant_id'],raw,
            attempt['usage_id'],attempt['protocol_call_id'],reconciled=True)
        print(json.dumps(dict(event='offline_snapshot_locked',snapshot=snapshot,binding_sha256=binding,
                              new_network_requests=0),ensure_ascii=False))
        return
    def pre_send():
        if not successor:
            require_prepared(owner,scope)
            return
        with worker.store.connect() as con:
            if (con.execute('SELECT 1 FROM provider_usage WHERE run_id=?',(execution,)).fetchone()
                    or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?',(execution,plan)).fetchone()
                    or target.exists()):
                raise ValueError('metadata_already_attempted')
        require_successor_quota(scope)

    pre_send()
    with owner.service.connect() as con:
        if con.execute('SELECT 1 FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,operation_id)).fetchone():
            raise ValueError('metadata_authorization_already_issued')
    if native_dialog('批准一次 ACRA C 分片官方元数据发现',
            f'新加坡 ACRA C 分片\n{DATASET_ID}\n\nGET {ENDPOINT}\n\n'
            '本次仅发出一次 Metadata GET，零重试，计入试点 5 次 API 额度。\n'
            + ('官方数据集版本或更新时间无法核验时停止并保留响应。\n' if successor else '') +
            '禁止 Initiate、Poll、CSV、企业数据读取、候选和 CRM 写入。\n'
            '本次审批不启用 Filtered Download，也不创建 Run。\n\n是否批准这一次请求？',0x124)!=6:
        print(json.dumps({'status':'BLOCKED','error':'owner_cancelled','real_get_attempts':0}))
        return
    with idle_or_safe_start(directory,connection):
        scope_gate()
        pre_send()
        actor=Principal(employee_id=OWNER_ID,role='admin',countries=employee['value']['countries'])
        def approve(con,_):
            issued=datetime.now(timezone.utc)
            if not owner._reusable(con,owner._current(con),connection,issued):raise ValueError('metadata_owner_session')
            grant=dict(payload,operation_id=operation_id,grant_id='acra_batch_metadata_'+operation_id,
                issued_at=issued.isoformat(),valid_until=(issued+timedelta(minutes=5)).isoformat())
            row=owner.service._insert(con,'acra_c_metadata_grant',OWNER_ID,grant,natural=operation_id)
            return dict(grant,id=row['id'])
        grant=owner.service._command(actor,operation_id,None,OPERATION,None,payload,approve,admin=True)

        def revalidate():
            scope_gate()
            with owner.service.connect() as con:
                saved=owner.service.get(grant['id'],con=con)
                row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(OWNER_ID,operation_id)).fetchone()
                audit=con.execute('SELECT id FROM audit WHERE actor=? AND target=? AND action=? AND result=\'success\'',
                                  (OWNER_ID,grant['id'],OPERATION)).fetchall()
            if (saved['owner']!=OWNER_ID or saved['kind']!='acra_c_metadata_grant' or saved['revision']!='0'
                    or saved['value']!={k:v for k,v in grant.items() if k!='id'} or not row or json.loads(row[0])!=grant
                    or len(audit)!=1 or not datetime.fromisoformat(grant['issued_at'])<=datetime.now(timezone.utc)<datetime.fromisoformat(grant['valid_until'])):
                raise ValueError('metadata_grant_invalid')
            return audit[0][0]

        _,protocol=store_paths(directory)
        config=load_batch_config(ROOT/'config').model_copy(update=dict(max_tasks=1,
            max_download_bytes=LIMITS['bytes'],max_records_per_task=LIMITS['rows'],min_interval_seconds=LIMITS['interval_seconds']))
        audit_id=revalidate()
        print(json.dumps({'event':'metadata_grant_committed','grant':grant,'audit_id':audit_id}),flush=True)
        result=discover(worker,BatchStore(protocol),config,scope,grant,revalidate,target,
                        require_dataset_version=successor)
        print(json.dumps({'event':'metadata_attempt_finished',**result},ensure_ascii=False),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'event':'metadata_stopped','error_type':type(error).__name__,
            'error_code':getattr(error,'code',None) or (str(error) if isinstance(error,ValueError) else None),
            'maintenance':getattr(error,'receipt',None)},ensure_ascii=False),flush=True)
        sys.exit(2)
