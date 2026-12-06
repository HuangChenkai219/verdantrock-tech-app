"""Attended BCA lookup through the registered DEV_LOCAL Owner and Worker."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import d4_workspaces as workspaces
from dev_acra_c_readiness import LOCK_FILE, idle_or_safe_start, safe_listener
from dev_acra_c_review import workspace_binding
from dev_acra_c_rights import require_local_target
from dev_local_owner import DevLocalOwner
from windows_dev import MAIN_WINDOW, LaunchError, artifact_path, existing_dev_window, get_local_api, validate_local
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.lead_collection.sg_bca import request_plan
from verdantrock_leads.worker.collection_live import _verified_decision
from verdantrock_leads.worker.contracts import CODES, WorkerError
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.sg_bca import (
    CATALOGUE_THROUGH, DECISION_ACTION, DECISION_KIND, EVIDENCE_ACTION, EVIDENCE_KIND, LICENCE, SOURCE,
    BcaLookupDecision, NativeBcaApproval,
    lookup_execution_id, require_lookup_available, stage_lookup,
)


def _listener(connection):
    listener = safe_listener(connection['port'])
    health = get_local_api(connection['port'], '/v1/health')['data']
    if listener[2] != 'DEV_LOCAL_NORMAL' or health.get('startup_profile') != listener[2]:
        raise WorkerError('normal_mode_required')
    return listener


def verify_parent_window(directory, profile, hwnd):
    from ctypes import POINTER, WinDLL, byref, create_unicode_buffer, wintypes

    desktop = existing_dev_window(directory, artifact_path(profile))
    if desktop is None:
        raise WorkerError('authorization_scope')
    user32 = WinDLL('user32', use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, POINTER(wintypes.DWORD)]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, wintypes.INT]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    pid = wintypes.DWORD()
    title = create_unicode_buffer(256)
    if (not user32.GetWindowThreadProcessId(hwnd, byref(pid)) or pid.value != desktop.pid
            or not user32.IsWindowVisible(hwnd) or not user32.GetWindowTextW(hwnd, title, len(title))
            or title.value != MAIN_WINDOW):
        raise WorkerError('authorization_scope')


def _accepted_local_uen(connection):
    """Resolve one already-admitted real SG lead through current, rights-filtered APIs."""
    def read(path):
        return get_local_api(connection['port'], path, token=connection['token'])['data']

    try:
        page = read('/v1/formal-leads?limit=2')
        if (page['total'] != 1 or page['partial'] is not False or page['next_offset'] is not None
                or len(page['items']) != 1):
            raise ValueError
        lead = page['items'][0]
        identity = str(UUID(lead['enterprise_id']))
        if (lead['country_code'] != 'SG' or lead['state'] not in {'prospect', 'converted'}
                or lead['id'] != stable_id('formal_sales_lead', identity)):
            raise ValueError
        fusion = read('/v1/lead-fusion/' + identity)
        candidate_id = str(UUID(fusion['candidate_id']))
        if (fusion['enterprise_id'] != identity or fusion['country_code'] != 'SG'
                or fusion['synthetic'] is not False or fusion['status'] != 'consistent'
                or fusion['review_status'] != 'evidence_usable'):
            raise ValueError
        candidate = read('/v1/acra-candidates/' + candidate_id)
        evidence = candidate['evidence']
        fields = candidate['fields']
        uen = fields['uen']
        request_plan(uen)
        if (candidate['id'] != candidate_id or candidate['status'] != 'evidence_usable'
                or not evidence or candidate['candidate_receipt']['committed'] is not True
                or fields.get('entity_type_description', fields.get('entity_type')) != 'Local Company'
                or identity != stable_id('registered_entity', 'SG-ACRA', uen)):
            raise ValueError
    except (KeyError, TypeError, ValueError, LaunchError):
        raise ApiError('bca_accepted_lead_unavailable', 409) from None
    return uen


def _candidate_local_uen(connection, candidate_id):
    """Revalidate an independently reviewed local registration without widening its rights."""
    try:
        candidate = str(UUID(str(candidate_id)))
        item = get_local_api(connection['port'], '/v1/acra-candidates/' + candidate,
                             token=connection['token'])['data']
        fields, evidence, receipt = item['fields'], item['evidence'], item['candidate_receipt']
        uen = fields['uen']
        request_plan(uen)
        now = datetime.now(timezone.utc)
        if (item['id'] != candidate or item['status'] != 'evidence_usable' or receipt['committed'] is not True
                or not receipt['receipt_id'] or not evidence['source_receipt_id'] or not evidence['snapshot_id']
                or fields.get('entity_type_description') != 'Local Company'
                or fields.get('entity_status_description') != 'Live Company'
                or min(datetime.fromisoformat(item[key]) for key in ('content_expires_at','review_expires_at')) <= now):
            raise ValueError
    except (KeyError, TypeError, ValueError, LaunchError):
        raise ApiError('bca_local_candidate_unavailable', 409) from None
    return uen


def _reviewed(owner, employee, worker, operation, uen, candidate_id):
    with owner.service.connect() as con:
        if not con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',
                           (DECISION_KIND, str(operation))).fetchone():
            return None
        payload, actor = _verified_decision(con, owner.service, DECISION_KIND, str(operation), DECISION_ACTION)
    decision = BcaLookupDecision.model_validate(payload['decision'])
    if (actor != employee['id'] or str(decision.owner_id) != actor or payload != decision.review_payload()
            or decision.synthetic or decision.operation_id != operation
            or decision.worker_authority != worker.authority_id or decision.evidence_candidate_id != candidate_id
            or (uen is not None and decision.uen != uen)):
        raise WorkerError('authorization_scope')
    return decision


def _receipt(worker, management, decision):
    execution = lookup_execution_id(worker.authority_id, decision.operation_id)
    with worker.store.connect() as con:
        run = con.execute('SELECT status,error_code FROM worker_runs WHERE id=?', (execution,)).fetchone()
        if run is None:
            return dict(state='authorized_not_started', requests=0)
        usage = con.execute('SELECT id,status,created_at FROM provider_usage WHERE run_id=?', (execution,)).fetchall()
        records = con.execute('''SELECT result_count FROM worker_steps WHERE run_id=?
            AND step_key LIKE 'request:%' ''', (execution,)).fetchone()
    retained, descriptors_verified = None, None
    matched = records[0] if records and len(usage) == 1 and usage[0]['status'] == 'ok' else None
    if decision.evidence_enterprise is not None and matched is not None:
        with management.connect() as con:
            row = con.execute('SELECT * FROM objects WHERE kind=? AND owner=? AND natural_key=?',
                              (EVIDENCE_KIND, str(decision.owner_id), execution)).fetchone()
            audit = row and con.execute("SELECT 1 FROM audit WHERE actor=? AND target=? AND action=? AND result='success'",
                                        (str(decision.owner_id), row['id'], EVIDENCE_ACTION)).fetchone()
            command = con.execute('SELECT digest FROM commands WHERE actor=? AND operation_id=?',
                                  (str(decision.owner_id), execution)).fetchone()
            if row and row['revision'] == 0 and audit and command:
                value = management._row(row)['value']
                if (value['enterprise_id'] == str(decision.evidence_enterprise) and value['execution_id'] == execution
                        and value.get('candidate_id') == (str(decision.evidence_candidate_id) if decision.evidence_candidate_id else None)
                        and value['authorization_operation_id'] == str(decision.operation_id)
                        and str(value['fingerprint']['usage_id']) == str(usage[0]['id']) and len(value['rows']) == matched
                        and command[0] == fingerprint(dict(action=EVIDENCE_ACTION, target=None, payload=value, revision=None))):
                    retained = len(value['rows'])
                    descriptors_verified = value.get('descriptor_projection_verified')
    return dict(state=run['status'], execution_id=execution,
                error=run['error_code'] if run['error_code'] in CODES and run['status'] != 'completed' else None,
                requests=len(usage), records=matched,
                retained_observations=retained, descriptor_projection_verified=descriptors_verified,
                current_eligibility_attested=False,
                attribution=dict(dataset='Listing of Registered Contractors', agency='BCA',
                                 source=SOURCE, licence=LICENCE, catalogue_through=CATALOGUE_THROUGH,
                                 date=usage[0]['created_at'][:10] if usage else None))


def native_bca_lookup(directory, connection, action, uen, dialog, *, operation=None, accepted_local_lead=False,
                      candidate_id=None):
    """Check scope, stage one Owner-confirmed lookup, or read its sanitized receipt."""
    if action not in {'status', 'lookup', 'receipt'} or sum((uen is not None, accepted_local_lead, candidate_id is not None)) != 1:
        raise WorkerError('invalid_input')
    if candidate_id is not None:
        candidate_id = UUID(str(candidate_id))
    if action != 'status':
        operation = UUID(str(operation))
    binding = workspace_binding(directory, connection)
    owner = DevLocalOwner(directory, read_only=action != 'lookup')
    employee = owner.require_existing(connection)
    worker = WorkerService(directory / 'worker.sqlite3')
    if (binding['owner_id'] != employee['id'] or 'SG' not in employee['value']['countries']
            or binding['worker_authority'] != worker.authority_id):
        raise WorkerError('authorization_scope')

    if action == 'receipt':
        decision = _reviewed(owner, employee, worker, operation, uen, candidate_id)
        return _receipt(worker, owner.service, decision) if decision else dict(state='approval_missing')
    def resolve_uen():
        if candidate_id is not None:
            return _candidate_local_uen(connection, candidate_id)
        return _accepted_local_uen(connection) if accepted_local_lead else uen

    if action == 'status':
        _listener(connection)
        require_local_target(binding)
        query = request_plan(resolve_uen())
        with worker.store.connect() as con:
            require_lookup_available(worker, con)
        return dict(state='ready', requests=query['maximum_requests'])

    with workspaces.file_lock(directory / LOCK_FILE), idle_or_safe_start(directory, connection):
        decision = _reviewed(owner, employee, worker, operation, uen, candidate_id)
        if decision:
            return _receipt(worker, owner.service, decision)
        listener = _listener(connection)
        require_local_target(binding)
        subject = resolve_uen()
        query = request_plan(subject)
        with worker.store.connect() as con:
            require_lookup_available(worker, con)
        retain = accepted_local_lead or candidate_id is not None
        retention_notice = ('若校验通过，将获准的四字段、来源指纹和历史目录日期关联到已核验的本机企业身份，'
                            '持久留在中国本机证据库供身份复核。不会保留响应原文、写入 CRM 或导出。'
                            if retain else '在中国本机内存校验，只留来源、计量及脱敏执行回执。')
        details = (
            f'根据企业登记号 {subject} 查询新加坡建设局 BCA 的承包商登记目录。\n'
            '来源为 data.gov.sg 的 Listing of Registered Contractors，适用 Singapore Open Data Licence。\n'
            f'{SOURCE}\n{LICENCE}\n\n'
            f'发送一次精确请求，最多读取 {query["maximum_records"]} 条、'
            f'{query["maximum_response_bytes"] // 1024} KiB。只接收登记号、注册工作类别、等级和有效期。'
            f'{retention_notice}'
            f'来源目录标注覆盖至 {CATALOGUE_THROUGH}。结果供历史身份核验参考，不能证明现时资质、行业或实际生产活动。'
            '零费用、无自动重试。是否继续？'
        )
        if dialog(None, details, 'BCA · 承包商登记核验', 0x124) != 6:
            return dict(state='cancelled')
        if (validate_local(directory) != connection or _listener(connection) != listener
                or workspace_binding(directory, connection) != binding):
            raise WorkerError('authorization_scope')
        require_local_target(binding)
        if resolve_uen() != subject:
            raise WorkerError('authorization_scope')
        with worker.store.connect() as con:
            require_lookup_available(worker, con)
        now = worker.clock()
        decision = BcaLookupDecision(operation_id=operation, owner_id=employee['id'], worker_authority=worker.authority_id,
            uen=subject, evidence_enterprise=stable_id('registered_entity', 'SG-ACRA', subject) if retain else None,
            evidence_candidate_id=candidate_id,
            issued_at=now, valid_until=now + timedelta(minutes=5), synthetic=False)
        payload = decision.review_payload()
        principal = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])

        def save(con, _):
            current = owner._current(con)
            if not current or current['id'] != employee['id'] or not owner._reusable(con, current, connection, worker.clock()):
                raise WorkerError('authorization_scope')
            for event in ('UPDATE', 'DELETE'):
                con.execute(f"""CREATE TRIGGER IF NOT EXISTS sg_bca_no_{event.lower()} BEFORE {event} ON objects
                    WHEN OLD.kind='{DECISION_KIND}' BEGIN SELECT RAISE(ABORT,'immutable BCA decision'); END""")
            row = owner.service._insert(con, DECISION_KIND, employee['id'], payload, str(operation))
            return dict(id=row['id'], **payload)

        owner.service._command(principal, str(operation), None, DECISION_ACTION, None, payload, save, admin=True)
        execution = stage_lookup(worker, decision, NativeBcaApproval(owner, connection))
        Worker(worker, lease_seconds=90).run_once(execution_id=execution)
        return _receipt(worker, owner.service, decision)
