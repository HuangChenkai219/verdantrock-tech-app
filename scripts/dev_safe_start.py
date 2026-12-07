"""Loopback DEV_LOCAL host with explicit diagnostic and operational profiles."""
from datetime import datetime, timezone
import secrets
import re
import socket
import sqlite3
import threading
import time
from pathlib import Path
from uuid import uuid4
from types import SimpleNamespace

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from starlette.exceptions import HTTPException as StarletteHTTPException
from verdantrock_leads.api.acra_candidates import install as install_acra_candidates
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.api.fusion_routes import install as install_fusion
from verdantrock_leads.api.formal_lead_routes import install as install_formal_leads
from verdantrock_leads.api.preconditions import operation_preconditions
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateError
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry
from verdantrock_leads.enrichment.fusion_authority import WebsiteEvidenceAccess, current_formal_website_name
from verdantrock_leads.lead_collection.contracts import stable_id
from verdantrock_leads.lead_collection.bca_history import project_directory_history
from verdantrock_leads.lead_collection.errors import LeadError
from verdantrock_leads.lead_collection.formal_leads import BATCH_ADMISSION_LIMIT, FormalLeadService
from verdantrock_leads.lead_collection.fusion_scoring import load_rules
from verdantrock_leads.lead_collection.scoring_settings import REFRESH_LIMIT, ScoringSettings
from verdantrock_leads.lead_collection.service import LeadCollectionService

import d4_workspaces as workspaces
from dev_local_owner import DevLocalOwner
from dev_formal_lead_rights import destination_catalog
from dev_windows_login_startup import login_startup_status


def create_safe_api(directory, connection, *, candidate_stores=None, operational=False):
    if operational and not (candidate_stores and candidate_stores.get('rights_registry')):
        raise workspaces.WorkspaceError('operational_workspace_binding_required')
    owner = DevLocalOwner(directory, read_only=not operational)
    profile_name = 'DEV_LOCAL_NORMAL' if operational else 'SAFE_START'
    config_dir=Path(__file__).resolve().parents[1]/'config'
    expected = workspaces.read_json(directory / 'd14b-employees.json')['admin']
    employee = owner.require_existing(connection)
    if employee['id'] != expected:
        raise workspaces.WorkspaceError('dev_local_owner_workspace_mismatch')
    if operational:
        registry = candidate_stores['rights_registry']
        if registry.management.path != owner.service.path:
            raise workspaces.WorkspaceError('operational_workspace_binding_required')
        # A running host shares Owner transactions. Read through SQLite's normal
        # locking instead of the immutable diagnostic connection.
        candidate_stores = dict(candidate_stores, rights_registry=RightsRegistry(
            owner.service, registry.binding, clock=registry.clock))
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = SimpleNamespace(isolated_root=directory,config_dir=config_dir)
    app.state.owner_runtime = None
    app.state.windows_login_startup=login_startup_status

    def response(data, error=None, status=200):
        payload = {'api_version': 'lead-http.v1', 'request_id': str(uuid4())}
        payload.update({'data': data} if error is None else {'error': {'code': error, 'fields': []}})
        return JSONResponse(payload, status_code=status, headers={'Cache-Control': 'no-store'})

    def existing_owner(request):
        supplied = request.headers.get('authorization', '').encode('utf-8')
        wanted = ('Bearer ' + connection['token']).encode('utf-8')
        if not secrets.compare_digest(supplied, wanted):
            return None
        try:
            employee = owner.require_existing(connection)
        except workspaces.WorkspaceError:
            return None
        return employee if employee['id'] == expected else None

    @app.middleware('http')
    async def read_only(request, call_next):
        if request.method != 'GET':
            allowed=request.method=='POST' and (re.fullmatch(r'/v1/acra-candidates/[a-f0-9-]{36}/review',request.url.path)
                                               or request.url.path=='/v1/acra-candidates/retention/cleanup')
            if operational and request.method=='POST':
                allowed=allowed or request.url.path in {'/v1/lead-fusion/scoring','/v1/lead-fusion/scoring/recompute',
                    '/v1/formal-leads/batch-admission','/v1/crm/lead-links/preview','/v1/crm/lead-links'} or bool(
                    re.fullmatch(r'/v1/formal-leads/[a-f0-9-]{36}/(?:admit|followups)'
                                 r'|/v1/lead-fusion/relationships/[a-f0-9-]{36}/[a-f0-9-]{36}'
                                 r'|/v1/crm/lead-links/[a-f0-9-]{36}/unlink',
                                 request.url.path))
            if not allowed:
                return response(None,'dev_local_route_write_unavailable' if operational else 'dev_local_safe_start_read_only',403)
            if existing_owner(request) is None:return response(None, 'owner_session_required',401)
            if request.headers.get('content-type','').split(';')[0]!='application/json':
                return response(None,'json_required',400)
            chunks=[]; size=0
            async for chunk in request.stream():
                size+=len(chunk)
                if size>8192:return response(None,'request_too_large',413)
                chunks.append(chunk)
            request._body=b''.join(chunks)
        return await call_next(request)

    @app.exception_handler(ApiError)
    async def candidate_error(request, error):
        return response(None,error.code,error.status)

    @app.exception_handler(StarletteHTTPException)
    async def unavailable_route(request, error):
        if error.status_code == 404:
            return response(None,'dev_local_route_unavailable' if operational else 'safe_start_route_unavailable',404)
        return response(None,'dev_local_http_error' if operational else 'safe_start_http_error',error.status_code)

    def require_owner(_permission):
        def require(request:Request):
            employee=existing_owner(request)
            if employee is None:raise ApiError('owner_session_required',401)
            return Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])
        return require

    ok = lambda request,data:response(data)
    candidates = install_acra_candidates(app,require=require_owner,ok=ok,
                            bearer=HTTPBearer(auto_error=False),verified_owner_session=True,
                            candidate_stores=candidate_stores)
    def verify_owner(con):
        current=owner._current(con)
        return current if owner._reusable(con,current,connection,datetime.now(timezone.utc)) else None

    leads = LeadCollectionService(directory/'leads.sqlite3',directory/'osm_leads.sqlite3',
                                  config_dir=config_dir,allow_writes=operational)
    from dev_sg_overture_review import current_permission as overture_permission
    leads.overture.permission_source=lambda:overture_permission(owner,connection)
    scoring = ScoringSettings(owner.service,lambda:load_rules(config_dir),verify_owner)
    def formal_website_subject(identity):
        lead_id = stable_id('formal_sales_lead', identity)
        try:
            row = formal.get(trusted_principal, lead_id)
        except ApiError:
            return None
        return current_formal_website_name(row, identity)

    app.state.formal_website_retention = 'disabled'
    app.state.formal_score_refresh = 'starting' if operational else 'disabled'
    website = WebsiteEvidenceAccess(owner.service,leads.database,verify_owner=verify_owner,
                                    formal_subject=formal_website_subject,
                                    retention_ready=lambda: app.state.formal_website_retention=='ready')
    app.state.website_evidence = website
    fusion = install_fusion(app,require=require_owner,ok=ok,leads=leads,
        candidate_store=lambda principal:candidates(principal,content=False) if candidate_stores and candidate_stores.get('rights_registry') else None,
        scoring=scoring,website_evidence=website.project,allow_scoring_save=operational,allow_relationship_write=operational,
        bca_history=lambda principal,row,store:project_directory_history(owner.service,verify_owner,principal,row,store))
    trusted_principal = Principal(employee_id=expected,role='admin',countries=employee['value']['countries'])
    formal = FormalLeadService(owner.service,lambda entity:fusion(trusted_principal).source(entity),verify_owner=verify_owner,
                               source_many=lambda entities:fusion(trusted_principal).sources(entities),
                               admission_cohort=lambda:fusion(trusted_principal).admission_cohort(BATCH_ADMISSION_LIMIT))
    install_formal_leads(app,require=require_owner,ok=ok,service=formal,allow_admission=operational,
        destinations=lambda:destination_catalog(candidate_stores.get('rights_registry') if candidate_stores else None,formal))
    if operational:
        from verdantrock_crm.repository import CrmRepository
        from verdantrock_crm.service import CrmService
        from verdantrock_leads.api.crm_routes import install as install_crm

        app.state.crm=CrmService(CrmRepository(directory/'crm.sqlite3',isolated_root=directory),
            employee_directory=lambda _:[owner.require_existing(connection)],lead_projection=formal.projection)
        formal.crm_status=app.state.crm.active_lead_customer
        install_crm(app,require=require_owner,ok=ok,key_revision=operation_preconditions)
        from verdantrock_leads.api.owner_workbench import install as install_owner_workbench

        install_owner_workbench(app,require=require_owner,ok=ok,candidates=candidates,formal=formal,
            registry=candidate_stores['rights_registry'])

        def refresh_formal_scores(offset):
            page = formal.list(trusted_principal,offset=offset,limit=REFRESH_LIMIT)
            identities = [row['enterprise_id'] for row in page['items'] if row['state'] in {'prospect','converted'}]
            scoring.refresh_current(trusted_principal,identities,lambda rules:fusion(trusted_principal,rules))
            return page['next_offset'] or 0

        app.state.refresh_formal_scores = refresh_formal_scores

    @app.get('/v1/health')
    def health():
        scheduler=getattr(app.state,'acra_scheduler_ready',None)
        return response(dict(status='ok', api_version='lead-http.v1', lead_contract='lead-collection.v1',
                             worker_contract='lead-worker.v1', mode='development',
                             production_auth_configured=False, real_network_enabled=False,
                             startup_profile=profile_name, worker_state='WORKER_DISABLED', scheduler_enabled=False,
                             acra_scheduler_host=scheduler is not None and scheduler.is_set(),
                             acra_worker_mode='scoped_on_demand',
                             formal_website_retention=app.state.formal_website_retention,
                             formal_score_refresh=app.state.formal_score_refresh,
                             local_business_writes=operational))

    @app.get('/v1/session')
    def session(request: Request):
        employee = existing_owner(request)
        if employee is None:
            return response(None, 'owner_session_required', 401)
        return response(dict(employee_id=employee['id'], role='admin', countries=employee['value']['countries']))

    @app.get('/v1/me')
    def profile(request: Request):
        employee = existing_owner(request)
        if employee is None:
            return response(None, 'owner_session_required', 401)
        value = {key: employee['value'][key] for key in ('display_name', 'role', 'countries', 'enabled', 'issuer')}
        preferences = employee['value'].get('preferences', {})
        value['preferences'] = {key: preferences[key] for key in ('locale', 'theme', 'timezone') if key in preferences}
        public = {key: employee[key] for key in ('id', 'kind', 'owner', 'revision')}
        return response(public | {'value': value})

    @app.get('/v1/owner/desktop-status')
    def owner_status(request: Request):
        if existing_owner(request) is None:
            return response(None, 'owner_session_required', 401)
        return response(dict(schema='owner-desktop-status.v1', enrolled=True, native_host_configured=False,
                             startup_profile=profile_name, worker_state='WORKER_DISABLED'))

    return app


def serve_safe_start(directory, connection, launch_window=None, *, candidate_stores=None, acra_scheduler_ready=None,
                     operational=False):
    """Keep the local API alive for the GUI, or until interrupted in API-only mode."""
    import uvicorn

    with (workspaces.file_lock(directory / 'd4-start.lock'),
          workspaces.file_lock(directory / 'd4-run.lock')):
        run = workspaces.read_run(directory)
        if (run and workspaces.process_owned(run, directory)) or workspaces.foreign_running(directory):
            raise workspaces.WorkspaceError('safe_start_backend_already_running')
        app = create_safe_api(directory, connection, candidate_stores=candidate_stores,operational=operational)
        app.state.acra_scheduler_ready=acra_scheduler_ready
        cleanup_stop = threading.Event()

        def maintain_evidence():
            score_offset = 0
            while not cleanup_stop.is_set():
                result = app.state.website_evidence.sweep_formal_retention()
                if result['state'] != 'busy':
                    app.state.formal_website_retention = result['state']
                if result['state']=='ready':
                    try:
                        score_offset = app.state.refresh_formal_scores(score_offset)
                    except (ApiError,CandidateError,LeadError,workspaces.WorkspaceError,sqlite3.Error,OSError):
                        app.state.formal_score_refresh = 'blocked'
                    else:
                        app.state.formal_score_refresh = 'ready'
                else:
                    app.state.formal_score_refresh = 'waiting_for_retention'
                cleanup_stop.wait(30 if result['state']=='ready' else 5)

        cleanup = threading.Thread(target=maintain_evidence, name='local-evidence-maintenance', daemon=True)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(('127.0.0.1', connection['port']))
            listener.listen()
            server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level='error',
                                                  proxy_headers=False, server_header=False,
                                                  timeout_graceful_shutdown=5))
            thread = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
            thread.start()
            if operational:
                cleanup.start()
            try:
                deadline = time.monotonic() + 15
                while not server.started and thread.is_alive() and time.monotonic() < deadline:
                    time.sleep(.05)
                if not server.started:
                    raise workspaces.WorkspaceError('safe_start_api_not_ready')
                mode = 'DEV_LOCAL_NORMAL' if operational else 'SAFE_START'
                print(f'{mode} | Loopback API ready. Global Worker disabled; scoped ACRA Worker is on demand.', flush=True)
                if launch_window is not None:
                    launch_window()
                else:
                    while thread.is_alive():
                        thread.join(timeout=.2)
            finally:
                cleanup_stop.set()
                if operational:
                    cleanup.join(timeout=5)
                server.should_exit = True
                thread.join(timeout=10)
                if thread.is_alive():
                    raise workspaces.WorkspaceError('safe_start_api_shutdown_incomplete')
