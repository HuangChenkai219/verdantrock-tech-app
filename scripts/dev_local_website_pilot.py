"""Prepare and execute the one Owner-approved VerdantRock website trial."""

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from d4_workspaces import base_path, read_json, workspace_path
from dev_local_owner import DevLocalOwner
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.enrichment.models import CompanyFact, EnrichmentRun, FieldEvidence, WebsitePermission
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.models import Base, Company, CompanyVerification, ReviewItem
from verdantrock_leads.worker.contracts import DEV_WEBSITE_PROVIDER, DevWebsiteAuthorization, TaskSpec, WorkerError
from verdantrock_leads.worker.dev_website import (DevWebsiteAdapter, DevWebsiteRegistry, NATIVE_APPROVAL_KIND,
    NATIVE_PILOT_NAME, NATIVE_PILOT_NAMES, NATIVE_RETEST_NAME, ORIGIN, PILOT_NAME, TECHNICAL_FIELDS, exact_pilot_urls,
    require_native_approval)
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


TASK = 'GLOBAL-LEADS-ACCELERATION-04'
PATHS = ('/', '/technology/ccra-dt')
RIGHTS = {
    'task': TASK, 'profile': 'DEV_LOCAL', 'origin': ORIGIN, 'method': 'GET',
    'registered_paths': ['/robots.txt', *PATHS], 'owner_page_ceiling': 10,
    'minimum_interval_seconds': 1, 'retention_scope': 'DEV_LOCAL isolated evidence database only',
    'purposes': ['company_description', 'product_description', 'public_business_information', 'public_business_contact'],
    'authority': 'Website operator approval provided in the GLOBAL-LEADS-ACCELERATION-04 task',
}
NATIVE_RIGHTS = {
    'profile': 'DEV_LOCAL', 'origin': ORIGIN, 'method': 'GET', 'purpose': 'first_party_website_validation',
    'registered_paths': ['/robots.txt', *PATHS], 'maximum_requests': len(PATHS) + 1,
    'maximum_request_bytes': 524288, 'cost_microusd': 0, 'maximum_runs': 1,
    'retention_scope': 'local isolated non-content field observations and request audit',
    'fields': sorted(TECHNICAL_FIELDS),
}


def write_json(path, data):
    with path.open('x', encoding='utf-8', newline='') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def registered_owner():
    pointer = read_json(base_path() / 'windows-dev-local.json')
    owner = DevLocalOwner(workspace_path(pointer['workspace_id']))
    with owner.service.connect() as connection:
        employee = owner._current(connection)
    if employee is None:
        raise ValueError('dev_local_owner_not_enrolled')
    return owner, employee['id']


def prepare(directory, owner, employee_id, *, native_reference=None):
    technical = directory.name in NATIVE_PILOT_NAMES
    if technical != bool(native_reference):
        raise WorkerError('authorization_scope')
    rights = NATIVE_RIGHTS if technical else RIGHTS
    source_id = fingerprint(rights)
    if technical:
        with owner.service.connect() as connection:
            require_native_approval(connection, employee_id, native_reference, source_id, PATHS, directory.name)
    directory.mkdir(exist_ok=False)
    engine = create_engine('sqlite:///' + (directory / 'website-evidence.sqlite3').as_posix())
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, session.begin():
            company = Company(company_name='VerdantRock Technology', normalized_name='verdantrock technology', country_code='ZZ')
            session.add(company)
            session.flush()
            # Seed the approved website relationship only. No place, registration or customer is created.
            website = WebsitePermission(company_id=company.internal_id, website_url=ORIGIN + '/',
                discovery_provider='manual', identity_status='human_confirmed', actor=employee_id, rights_basis=source_id)
            session.add(website)
            session.flush()
            EnrichmentService(session, owner_website_source=source_id).permit(
                website.id, employee_id, source_id, ORIGIN + '/')
            company_id, site_id = company.internal_id, website.id
    finally:
        engine.dispose()
    adapter = DevWebsiteAdapter(owner, directory, site_id, company_id, source_id, PATHS)
    worker = WorkerService.create(adapter.worker_path, provider_registry=DevWebsiteRegistry(adapter))
    now = datetime.now(timezone.utc)
    spec = TaskSpec.model_validate(dict(provider=DEV_WEBSITE_PROVIDER, handler='provider', website_permission_id=site_id,
        scope=dict(country_code='ZZ', region='dev_local_website_validation', industries=['public_website'],
                   purposes=['contact_evidence'], providers=[DEV_WEBSITE_PROVIDER]),
        schedule=dict(timezone='UTC', local_time='00:00:00', anchor_date=now.date()),
        limits=dict(max_requests=len(adapter.urls), max_records=20, max_bytes=len(adapter.urls)*adapter.config.max_response_bytes)))
    plan = worker.create_plan(spec, enabled=True)
    grant = DevWebsiteAuthorization(authority_id=worker.authority_id, scope_hash=plan['scope_hash'],
        valid_from=now, valid_until=now+timedelta(minutes=30), minimum_interval_seconds=1,
        maximum_requests=len(adapter.urls), maximum_requests_per_run=len(adapter.urls), maximum_requests_per_day=len(adapter.urls),
        license_version=adapter.permission_version, actor=employee_id,
        reference=native_reference or 'Owner-approved VerdantRock site DEV_LOCAL test')
    adapter.bind_grant(grant)
    worker.install_authorization(grant)
    worker.bind_authorization(plan['plan_id'], grant.authorization_id)
    worker.set_source_policy(DEV_WEBSITE_PROVIDER, approved=True, license_version=adapter.permission_version)
    run = worker.trigger(plan['plan_id'], TASK)
    registration = {'rights': rights, 'rights_sha256': source_id, 'company_id': company_id, 'website_permission_id': site_id,
        'plan_id': plan['plan_id'], 'execution_id': run['execution_id'], 'grant': grant.model_dump(mode='json')}
    write_json(directory / 'authorization-registration.json', registration)
    return {'phase': 'prepared', 'execution_id': run['execution_id'], 'expires_at': grant.valid_until.isoformat()}


def execute(directory, owner, employee_id, *, read_only=False):
    registration = read_json(directory / 'authorization-registration.json')
    rights = NATIVE_RIGHTS if directory.name in NATIVE_PILOT_NAMES else RIGHTS
    if registration['rights'] != rights or registration['rights_sha256'] != fingerprint(rights):
        raise ValueError('website_scope_changed')
    grant = DevWebsiteAuthorization.model_validate(registration['grant'])
    if grant.actor != employee_id:
        raise ValueError('dev_local_owner_mismatch')
    adapter = DevWebsiteAdapter(owner, directory, registration['website_permission_id'], registration['company_id'],
                                registration['rights_sha256'], PATHS)
    adapter.bind_grant(grant)
    worker = WorkerService(adapter.worker_path, provider_registry=DevWebsiteRegistry(adapter))
    identity = registration['execution_id']
    if worker.run(identity)['plan_id'] != registration['plan_id']:
        raise WorkerError('authorization_scope')
    if not read_only and worker.run(identity)['status'] != 'queued':
        raise ValueError('website_pilot_already_started')
    began = datetime.now(timezone.utc)
    claimed = False if read_only else Worker(worker, lease_seconds=90).run_once(execution_id=identity)
    run = worker.run(identity)
    with worker.store.connect() as connection:
        usage = [dict(row) for row in connection.execute('SELECT id,operation,status,cost_microusd FROM provider_usage WHERE run_id=? ORDER BY id', (identity,))]
    with Session(adapter.engine) as session:
        job = session.get(EnrichmentRun, identity)
        proposals = [{key:getattr(row,key) for key in ('evidence_id','field_name','field_value','source_url','verification_status','notes')}
                     for row in session.scalars(select(FieldEvidence).order_by(FieldEvidence.field_name))]
        review = [dict(review_id=row.id,evidence_id=row.source_record_id) for row in session.scalars(select(ReviewItem))]
        result = {'execution_id': identity, 'status': run['status'], 'error_code': run['error_code'], 'claimed': claimed,
                  'elapsed_ms': round((datetime.now(timezone.utc)-began).total_seconds()*1000, 3),
                  'receipt': run['receipt'], 'usage': usage, 'enrichment': json.loads(job.metrics_json) if job else None,
                  'field_evidence': proposals, 'manual_review': review,
                  'company_fact_rows': session.scalar(select(func.count()).select_from(CompanyFact)),
                  'company_verification_rows': session.scalar(select(func.count()).select_from(CompanyVerification)),
                  'owner_binding_sha256': sha256(employee_id.encode()).hexdigest()}
    if not read_only and not adapter.technical:
        write_json(directory / 'run-result.json', result)
    if adapter.technical:
        evidence = result['enrichment'] or {}
        return dict(state=run['status'], execution_id=identity, error=run['error_code'], requests=len(usage),
                    request_states=sorted(item['status'] for item in usage), zero_cost=all(not item['cost_microusd'] for item in usage),
                    field_observations=evidence.get('field_count'), fields=sorted({item['field'] for item in evidence.get('observations', ())}),
                    content_rows=len(proposals), company_facts=result['company_fact_rows'],
                    manual_review_rows=len(review), evidence_digest=fingerprint(evidence) if evidence else None)
    return {'phase': 'executed', 'status': run['status'], 'requests': len(usage), 'fields': len(proposals)}


def native_review(directory, connection, action, dialog=None):
    from dev_sg_website_review import _listener
    from d4_workspaces import file_lock
    from windows_dev import validate_local

    owner = DevLocalOwner(directory)
    employee = owner.require_existing(connection)
    is_retest = action.startswith('retest')
    sample = base_path() / NATIVE_PILOT_NAME
    target = base_path() / NATIVE_RETEST_NAME if is_retest else sample
    if action in {'receipt', 'retest-receipt'}:
        return execute(target, owner, employee['id'], read_only=True) if target.is_dir() else {'state': 'not_started'}
    listener = _listener(connection)

    def require_retestable():
        previous = execute(sample, owner, employee['id'], read_only=True) if sample.is_dir() else {}
        if (previous.get('state') != 'failed' or previous.get('error') != 'handler_failed'
                or previous.get('request_states') != ['ok'] * NATIVE_RIGHTS['maximum_requests']
                or previous.get('field_observations') is not None or previous.get('zero_cost') is not True):
            raise WorkerError('unsafe_resume')

    if action in {'status', 'retest-status'}:
        if is_retest:
            require_retestable()
        return {'state': 'already_prepared' if target.exists() else 'ready_for_native_review', 'requests': NATIVE_RIGHTS['maximum_requests']}
    if action not in {'collect', 'retest'} or dialog is None:
        raise WorkerError('authorization_scope')

    with file_lock(directory / 'first-party-website-sample.lock'):
        if target.exists():
            return {'state': 'result_check_required'}
        if is_retest:
            require_retestable()
        pages = '\n'.join(exact_pilot_urls(PATHS))
        intent = '复测官网解析修复，保留上一次执行及请求账本。' if is_retest else '验证本公司的官方网站。'
        detail = (f'{intent}仅访问以下地址：\n{pages}\n\n'
                  '遵守 robots.txt，最多 3 次请求，每个响应不超过 512 KiB，费用为零。\n'
                  '解析公司名称、官网、产品、业务描述及经营角色。本机隔离技术库仅保存字段指纹、出处及解析证据。'
                  '页面正文、电话、邮箱均不留存；样本不进入销售线索、客户或导出。')
        if dialog(None, detail, '绿磐科技官网 · 单次技术验证', 0x124) != 6:
            return {'state': 'cancelled'}
        if target.exists() or validate_local(directory) != connection or _listener(connection) != listener:
            raise WorkerError('authorization_scope')
        actor = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])
        operation = str(uuid4())
        scope = dict(source=fingerprint(NATIVE_RIGHTS), paths=list(PATHS), fields=sorted(TECHNICAL_FIELDS), target=target.name)

        def approve(con, _):
            now = datetime.now(timezone.utc)
            if not owner._reusable(con, owner._current(con), connection, now):
                raise WorkerError('authorization_revoked')
            return owner.service._insert(con, NATIVE_APPROVAL_KIND, employee['id'],
                scope | {'valid_until': (now + timedelta(minutes=30)).isoformat()}, operation)

        owner.service._command(actor, operation, None, 'first_party_website_sample_approved', None, scope, approve, admin=True)
        prepare(target, owner, employee['id'], native_reference=operation)
        return execute(target, owner, employee['id'])


def native_dialog(hwnd, desktop_path):
    from ctypes import byref, c_void_p, windll
    from ctypes.wintypes import DWORD
    import psutil

    parent = c_void_p(hwnd)
    pid = DWORD()
    if hwnd <= 0 or not windll.user32.IsWindow(parent) or not windll.user32.GetWindowThreadProcessId(parent, byref(pid)):
        raise WorkerError('authorization_scope')
    if Path(psutil.Process(pid.value).exe()).resolve() != desktop_path:
        raise WorkerError('authorization_scope')
    return lambda _window, message, title, flags: windll.user32.MessageBoxW(parent, message, title, flags)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare','execute','status','collect','receipt','retest','retest-status','retest-receipt'))
    parser.add_argument('--desktop-parent', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.phase in {'prepare','execute'}:
        owner, employee_id = registered_owner()
        result = (prepare if args.phase == 'prepare' else execute)(base_path() / PILOT_NAME, owner, employee_id)
    else:
        from windows_dev import artifact_path, check_artifact, local_workspace, validate_local

        collect = args.phase in {'collect', 'retest'}
        if collect and args.desktop_parent is None:
            parser.error('main desktop window required')
        directory = local_workspace(create=False)
        desktop_path = artifact_path(check_artifact()).resolve(strict=True)
        dialog = native_dialog(args.desktop_parent, desktop_path) if collect else None
        result = native_review(directory, validate_local(directory), args.phase, dialog)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
