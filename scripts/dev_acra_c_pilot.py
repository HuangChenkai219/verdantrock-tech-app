"""DEV_LOCAL Owner review for one ACRA C pilot. This entry cannot send requests."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import sqlite3
from uuid import UUID, uuid4

import d4_workspaces as workspaces
from dev_local_owner import DevLocalOwner
from windows_dev import local_workspace, validate_local
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.b2b_sources.acra.adapter import rights_for
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.filtered_transport import DATASET_ID, download_body
from verdantrock_leads.b2b_sources.acra.pilot_rights import CandidateObservationRights
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.management.service import digest
from verdantrock_leads.worker.acra_pilot import (
    LIMITS, PILOT_CANDIDATE_DB, PILOT_DECISION_COMMAND, PILOT_PROTOCOL_DB, READINESS_PILOT, SUCCESSOR_PILOT,
    decision_parts, readiness_plan_id, readiness_spec, successor_execution_policy, successor_storage_policy,
)
from verdantrock_leads.worker.contracts import TaskSpec, task_hash


PURPOSES = ['internal_research', 'lead_discovery', 'human_review']


def _authority(owner, plan_id):
    path = workspaces.safe_path(owner.directory / 'worker.sqlite3')
    if any(Path(str(path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
        raise workspaces.WorkspaceError('acra_pilot_worker_sidecar_present')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)) as con:
        con.execute('PRAGMA query_only=ON')
        data = dict(con.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path','mode')"))
        plan = con.execute('SELECT scope_hash,spec_json,authorization_id,enabled,revision FROM worker_plans WHERE id=?',(plan_id,)).fetchone() if plan_id else None
    if data.get('authority_path') != str(path) or data.get('mode') != 'isolated_only':
        raise workspaces.WorkspaceError('acra_pilot_worker_binding_mismatch')
    if plan_id:
        if not plan:
            raise workspaces.WorkspaceError('acra_pilot_plan_required')
        spec=TaskSpec.model_validate_json(plan[1]); selection=spec.acra_selection
        readiness=plan_id in {readiness_plan_id(data['authority_id'],pilot)
                             for pilot in (READINESS_PILOT,SUCCESSOR_PILOT)}
        if readiness and (plan[2] is not None or plan[3] or plan[4]!=1
                or spec!=readiness_spec(spec.schedule.anchor_date) or plan[0]!=task_hash(spec)):
            raise workspaces.WorkspaceError('acra_pilot_plan_scope')
        if (not (readiness or plan[2]) or spec.provider!='sg_acra' or spec.scope.country_code!='SG' or spec.handler!='provider'
                or selection is None or (selection.shard,selection.dataset_id,selection.side,selection.code)!=('C',DATASET_ID,'primary','23951')
                or spec.limits.max_requests>LIMITS['total_requests'] or spec.limits.max_records>LIMITS['rows']
                or spec.limits.max_bytes>LIMITS['bytes'] or spec.limits.max_cost_usd!=0):
            raise workspaces.WorkspaceError('acra_pilot_plan_scope')
    return data['authority_id'],plan[0] if plan else None,plan[2] if plan else None


def preview(owner, connection, operation_id, *, issued_at=None, plan_id=None):
    """Recompute the complete fixed scope. The execution ID is reserved in the proposal only."""
    operation = UUID(operation_id)
    if operation.version != 4 or str(operation) != operation_id:
        raise ValueError('acra_pilot_operation_invalid')
    employee = owner.require_existing(connection)
    if 'SG' not in employee['value']['countries']:
        raise workspaces.WorkspaceError('acra_pilot_owner_scope')
    issued = issued_at or datetime.now(timezone.utc)
    if issued.tzinfo is None:
        raise ValueError('acra_pilot_time_invalid')
    expiry = issued + timedelta(minutes=30)
    retention = issued + timedelta(days=30)
    authority, _, _ = _authority(owner, None)
    successor = plan_id == readiness_plan_id(authority, SUCCESSOR_PILOT)
    reference = None
    if successor:
        from dev_acra_c_readiness import successor_reference
        previous, reference = successor_reference(owner, connection)
        retention = min(retention, datetime.fromisoformat(previous['retention_until']))
        if retention <= issued:
            raise ValueError('acra_pilot_source_rights_expired')
        # The inert proposal can cross a UTC quota rollover. Network grants
        # retain their separate five- and ten-minute validity windows.
        expiry = min(issued + timedelta(days=1), retention)
    config = load_acra(Path(__file__).resolve().parents[1] / 'config')
    base_rights = rights_for(config, DATASET_ID)
    if (base_rights.provider_id, base_rights.product_id, base_rights.fields, base_rights.license_url) != (
            'sg_acra', 'corporate_entities', ['company_name'], 'https://data.gov.sg/open-data-licence'):
        raise ValueError('acra_pilot_source_policy_changed')
    if any(getattr(base_rights, field) != 'permitted' for field in ('commercial_internal','b2b_prospecting','retention')):
        raise ValueError('acra_pilot_source_rights_denied')
    if base_rights.reviewed_at > issued or (base_rights.expires_at is not None and base_rights.expires_at < retention):
        raise ValueError('acra_pilot_source_rights_expired')
    rights = base_rights.model_copy(update={'crm_storage':'denied','csv_export':'denied','expires_at':retention,
        'reviewer':employee['id'],'reviewed_at':issued,
        'retention_note':'C shard candidate observation and human review only; non-personal, no addresses or redistribution.'})
    body = download_body(live_company_only=True)
    if successor:
        worker_scope_hash, authorization_id = task_hash(readiness_spec(issued.date())), None
    else:
        authority, worker_scope_hash, authorization_id = _authority(owner, plan_id)
    execution = stable_id('worker_execution',authority,plan_id,'manual:'+operation_id) if plan_id else None
    observation=CandidateObservationRights(grant=rights,source_fields=body['columnNames'],purposes=PURPOSES)
    readiness=plan_id==readiness_plan_id(authority)
    draft = dict(profile='DEV_LOCAL', pilot=SUCCESSOR_PILOT if successor else READINESS_PILOT if readiness else 'OSS-01.5.2.2', operation_id=operation_id,
        execution_id=execution, plan_id=plan_id, worker_scope_hash=worker_scope_hash,
        authorization_id=authorization_id, candidate_path=str(owner.directory/PILOT_CANDIDATE_DB),
        protocol_path=str(owner.directory/PILOT_PROTOCOL_DB),
        owner_employee_id=employee['id'], management_path=str(owner.service.path),
        worker_authority_id=authority, worker_path=str(owner.directory/'worker.sqlite3'),
        dataset_id=DATASET_ID, source_page=config.dataset('C').page_url, licence_version=config.license_name,
        reviewed_source_policy_sha256=fingerprint(base_rights.model_dump(mode='json')),
        candidate_rights=rights.model_dump(mode='json'), observation_rights=observation.model_dump(mode='json'),
        columns=body['columnNames'], filters=body['filters'],
        purposes=list(PURPOSES), limits=dict(LIMITS), issued_at=issued.isoformat(), expires_at=expiry.isoformat(),
        retention_until=retention.isoformat(), live_version=None, schema_sha256=None)
    if successor:
        draft['historical_schema_reference'] = reference
        draft['execution_policy'] = successor_execution_policy()
        draft['storage_policy'] = successor_storage_policy(observation)
    return draft


def confirm(owner, connection, draft, approved_sha256):
    """One local Owner confirmation, three audit decisions and one command receipt."""
    issued = datetime.fromisoformat(draft['issued_at'])
    now = datetime.now(timezone.utc)
    if not issued <= now < datetime.fromisoformat(draft['expires_at']) or draft != preview(owner, connection, draft['operation_id'], issued_at=issued, plan_id=draft['plan_id']):
        raise workspaces.WorkspaceError('acra_pilot_scope_changed_or_expired')
    scope_sha = fingerprint(draft)
    if not secrets.compare_digest(scope_sha, approved_sha256):
        raise workspaces.WorkspaceError('acra_pilot_confirmation_mismatch')
    if draft['pilot']==READINESS_PILOT:
        from dev_acra_c_readiness import require_prepared
        require_prepared(owner, draft)
    if draft['pilot']==SUCCESSOR_PILOT:
        from dev_acra_c_readiness import require_successor_plan
        require_successor_plan(owner, draft)
    employee = owner.require_existing(connection)
    actor = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])

    def work(con, _):
        current = owner._current(con)
        if not owner._reusable(con, current, connection, datetime.now(timezone.utc)) or current['id'] != actor.employee_id:
            raise ApiError('owner_session_required',401)
        parts = decision_parts(draft)
        results = []
        for action, data in parts.items():
            row = owner.service._insert(con, 'acra_c_pilot_decision', actor.employee_id,
                dict(action=action, data=data, scope_sha256=scope_sha, operation_id=draft['operation_id'],
                     approved_at=now.isoformat(), send_enabled=False), natural=draft['operation_id']+':'+action)
            owner.service._audit(con, actor.employee_id, row['id'], 'acra_c_pilot_decision_'+action,
                                 detail={'scope_sha256':scope_sha})
            results.append({'id':row['id'],'action':action})
        return dict(state='review_recorded', operation_id=draft['operation_id'], execution_id=draft['execution_id'],
                    owner_employee_id=actor.employee_id, scope_sha256=scope_sha, decisions=results,
                    send_enabled=False, live_version=None, schema_sha256=None, scope=draft,
                    session_binding_sha256=digest(connection['token']))

    return owner.service._command(actor, draft['operation_id'], None, PILOT_DECISION_COMMAND, None,
                                  {'scope_sha256':scope_sha}, work, admin=True)


def show_review(draft, *, record_review, dialog):
    review_ready = bool(record_review and draft['execution_id'] and draft['worker_scope_hash'])
    fields = ('execution_id','dataset_id','source_page','licence_version','columns','filters',
              'purposes','limits','retention_until','expires_at','live_version','schema_sha256')
    message = ('真实发送关闭 · WORKER_DISABLED\n版本和 Schema 尚未核验，未开放最终执行确认。\n'
               '候选 RightsGrant：待负责人确认。\n'
               + ('是否记录三项范围审阅？本操作不启动 Worker。\n\n' if review_ready else '\n')
               + json.dumps({key:draft[key] for key in fields}, ensure_ascii=False, indent=1)
               + '\n\nCRM 写入、CSV 导出及第三方分发：拒绝。')
    if draft['pilot'] in {READINESS_PILOT, SUCCESSOR_PILOT}:
        filters='\n'.join(f"{item['columnName']} = {item['value']}" for item in draft['filters'])
        limits_text = ''
        if draft['pilot']==SUCCESSOR_PILOT:
            limits_text = ('一次手动定向执行，计划保持禁用，无常设批准和日程任务。\n'
                           '上列九字段在通过投影与来源校验后，可进入隔离候选及观察库。'
                           '通过边界检查的原文可在期限内加密留证，未知字段或不符范围只记录摘要。\n')
        message=(f"新加坡 ACRA C 分片 · Filtered Download\n{draft['source_page']}\n"
                 f"数据集 {draft['dataset_id']} · 许可 {draft['licence_version']}\n\n"
                 f"{filters}\n\n字段（按投影顺序）\n"+'\n'.join(draft['columns'])+'\n\n'
                 '用途：内部研发、线索发现和人工复核。CRM、CSV 导出及再分发均禁止。\n'
                 f"留存截止（UTC）{draft['retention_until']}\n审阅有效期（UTC）{draft['expires_at']}\n"
                 '预算：API 5 次、Poll 2 次、文件 1 次、合计 6 次、2 MiB、20 行；间隔至少 13 秒，零重试、零费用。\n\n'
                 + limits_text +
                 '首次官方 API 版本及 Schema Hash 待发现。本次只做范围审阅。后续若版本或结构不兼容，停止执行。\n'
                 'Worker、Scheduler 和真实发送关闭。请选择是否记录三项范围审阅。')
    choice = dialog(None,message,'ACRA C · Owner 范围审阅',0x124 if review_ready else 0x40)
    return review_ready and choice == 6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record-review', action='store_true', help='Record a non-executable review after confirmation')
    parser.add_argument('--owner-window', action='store_true', help='Show the fixed scope in a native Windows window')
    parser.add_argument('--plan-id')
    args = parser.parse_args()
    if args.record_review and not (args.owner_window and args.plan_id):
        parser.error('--record-review requires --owner-window and --plan-id')
    try:
        directory = local_workspace(create=False)
        connection = validate_local(directory)
        owner = DevLocalOwner(directory, read_only=not args.record_review)
        draft = preview(owner, connection, str(uuid4()), plan_id=args.plan_id)
        if args.record_review and draft['pilot'] in {READINESS_PILOT,SUCCESSOR_PILOT}:
            parser.error('use dev_acra_c_readiness.py review for the prepared readiness plan')
        scope_sha = fingerprint(draft)
        print(json.dumps({'scope':draft,'scope_sha256':scope_sha,'send_enabled':False}, ensure_ascii=False, indent=2))
        if args.owner_window:
            from ctypes import windll
            if show_review(draft,record_review=args.record_review,dialog=windll.user32.MessageBoxW):
                receipt=confirm(owner,connection,draft,scope_sha)
                print(json.dumps({k:v for k,v in receipt.items() if k not in {'session_binding_sha256','scope'}},ensure_ascii=False))
    except (ApiError, ValueError, OSError, sqlite3.Error, EOFError):
        parser.exit(2, 'ACRA C review was not recorded. Check the registered Owner, scope and SQLite bindings.\n')


if __name__=='__main__':
    main()
