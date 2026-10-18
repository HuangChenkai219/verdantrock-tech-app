"""Identity-only HTTPS rehearsal and read-only company readiness.

This module cannot compose a live transport. A company-controlled TLS endpoint,
reviewed company settings and a separate approval are still required. Rehearsal
attempts reuse UsageLedger in the isolated management file; no business budget
or historical authorization is copied, restored or consumed.
"""
from datetime import datetime,timedelta,timezone
import os
from urllib.parse import urlsplit

from fastapi import FastAPI,Request
from fastapi.responses import HTMLResponse,JSONResponse

from ..api.auth import ApiError,PERMISSIONS
from ..lead_collection.contracts import fingerprint
from ..multi_source.config import Limits
from ..multi_source.types import ProviderError
from ..multi_source.usage import UsageLedger
from .service import stamp
from .wecom import WecomFlow,member_id
from .wecom_gateway import ServerWecomGateway,OfflineWecomTransport

PROVIDER='wecom_identity_rehearsal'
SESSION_COOKIE='__Host-vr_identity_trial'
COMPANY_CHECKS=('corp_and_agent_binding','application_enabled_and_visibility','web_login_configuration',
    'member_read_permission','company_domain_and_tls','trusted_outbound_ip',
    'actual_quota_and_fees','protected_server_secret_custody','preprovisioned_researcher',
    'trusted_runtime_and_log_policy')


def environment_readiness()->dict:
    """Presence and syntax checks only; never read Secret values or access DNS."""
    from ..b2b_sources.acra.network_environment import network_permission
    from .wecom import WecomSettings
    names=dict(corp_id='VERDANTROCK_WECOM_CORP_ID',agent_id='VERDANTROCK_WECOM_AGENT_ID',
        redirect_uri='VERDANTROCK_WECOM_REDIRECT_URI')
    missing=[v for v in names.values() if not os.environ.get(v)]
    valid=False
    if not missing:
        try:WecomSettings(**{k:os.environ[v] for k,v in names.items()});valid=True
        except Exception:pass
    return dict(stage='offline_environment_preparation',real_http_requests=0,
        configuration_syntax_valid=valid,missing_configuration_names=missing,
        secret_variable_present='VERDANTROCK_WECOM_APP_SECRET' in os.environ,secret_value_read=False,
        network_permission=network_permission(),company_checks=[dict(item=k,status='unknown') for k in COMPANY_CHECKS],
        production_access=False,live_execution_ready=False,live_authorization_created=False,
        public_https_verified=False,identity_rehearsal_available=True)


class IdentityTrial:
    """One immutable rehearsal scope per isolated store; existing UsageLedger.

    Ordinary SQLite transactions do not make multiple databases atomic. Here
    the cap, scope, employee and reservations deliberately share one file.
    A reserved/failed attempt blocks continuation, never replenishes capacity.
    """
    def __init__(self,management,identity):
        self.management,self.identity=management,identity
        self.limits=Limits(max_requests_per_run=5,max_requests_per_day=5,
            monthly_budget_usd=0,min_interval_seconds=0,retries=0)
        # Explicit preparation has already initialized this table in isolation.
        self.ledger=UsageLedger(management.path,initialize=False,reservation_guard=self._guard)
        with management.connect() as con:self._row(con)

    @classmethod
    def prepare_rehearsal(cls,management,config,employee_id):
        """Inert rehearsal only, not a company authorization or account opener."""
        with management.connect(True) as con:
            if con.execute("SELECT 1 FROM objects WHERE kind='wecom_identity_trial'").fetchone():
                raise ApiError('trial_already_prepared',409)
            row=management.get(employee_id,con=con);v=row['value']
            if row['kind']!='employee' or not v['enabled'] or v['role']!='researcher' or v['issuer']!=config.issuer:
                raise ApiError('trial_employee_not_admitted',403)
            subject=member_id(dict(errcode=0,userid=v['subject']))
            scope=dict(config_hash=fingerprint(config.model_dump()),employee_id=employee_id,
                subject_hash=fingerprint(subject),countries=v['countries'],role='researcher',max_attempts=5,
                mode='isolated_rehearsal',expires_at=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat())
            row=management._insert(con,'wecom_identity_trial','offline_operator',dict(scope=scope,
                scope_hash=fingerprint(scope),status='prepared',browser_started=False),natural='single_rehearsal')
            management._audit(con,'offline_operator',row['id'],'identity_rehearsal_prepare',detail={'synthetic':True})
        UsageLedger(management.path)  # existing schema, isolated file only
        return cls(management,row['id'])

    def _row(self,con):
        row=self.management.get(self.identity,con=con)
        if row['kind']!='wecom_identity_trial':raise ApiError('trial_scope_invalid',403)
        return row

    def _validate(self,row,con):
        v=row['value'];scope=v['scope']
        if (fingerprint(scope)!=v['scope_hash'] or scope['mode']!='isolated_rehearsal' or
            scope['max_attempts']!=5 or scope['expires_at']<=stamp()):
            raise ApiError('trial_scope_invalid',403)
        employee=self.management.get(scope['employee_id'],con=con)['value']
        if (not employee['enabled'] or employee['role']!='researcher' or employee['countries']!=scope['countries'] or
            fingerprint(employee['subject'].lower())!=scope['subject_hash']):raise ApiError('trial_employee_changed',403)

    def _guard(self,con,provider,run_id,operation,cost):
        # UsageLedger's connection uses tuple rows, while ManagementService
        # intentionally uses sqlite3.Row. Resolve the scope with the same txn.
        import sqlite3
        con.row_factory=sqlite3.Row
        row=self._row(con);self._validate(row,con)
        if provider!=PROVIDER or run_id!=self.identity or cost!=0 or operation not in {'gettoken','getuserinfo','member'}:
            raise ApiError('trial_scope_invalid',403)
        if row['value']['status'] not in {'prepared','started'}:raise ApiError('trial_stopped',409)
        if con.execute("SELECT 1 FROM provider_usage WHERE provider=? AND status!='ok'",(PROVIDER,)).fetchone():
            raise ApiError('trial_needs_reconciliation',409)

    def reserve(self,operation):
        try:return self.ledger.reserve(PROVIDER,self.identity,operation,'identity_rehearsal_unpriced',0,self.limits)
        except ProviderError:raise ApiError('trial_request_limit',429) from None

    def finish(self,reservation,receipt):
        """One-way settlement; never clears or retries an unknown reservation."""
        if receipt.get('synthetic') is not True:raise ApiError('live_trial_not_admitted',503)
        ok=receipt['category']=='response_received'
        with self.management.connect(True) as con:
            row=con.execute('SELECT * FROM provider_usage WHERE id=? AND provider=? AND run_id=?',
                (reservation,PROVIDER,self.identity)).fetchone()
            if not row or row['status']!='reserved' or row['operation']!=receipt['operation']:
                raise ApiError('trial_settlement_conflict',409)
            uncertain=not ok and receipt.get('http_status') is None
            if not uncertain:
                con.execute('UPDATE provider_usage SET status=? WHERE id=?',('ok' if ok else 'format_error',reservation))
            if not ok:
                trial=self._row(con);self.management._update(con,trial,dict(trial['value'],
                    status='needs_reconciliation' if uncertain else 'blocked'))
            self.management._audit(con,'identity_gateway',self.identity,'identity_trial_attempt',
                detail={'reservation':reservation,'category':receipt['category'],'synthetic':True})

    def start_browser(self):
        with self.management.connect(True) as con:
            row=self._row(con);self._validate(row,con);v=row['value']
            if v['browser_started'] or v['status']!='prepared':raise ApiError('trial_already_started',409)
            self.management._update(con,row,dict(v,browser_started=True,status='started'))

    def stop(self):
        with self.management.connect(True) as con:
            row=self._row(con);self.management._update(con,row,dict(row['value'],status='blocked'))

    def complete_rehearsal(self):
        """Logout ends a healthy rehearsal; never clears a failure or reservation."""
        with self.management.connect(True) as con:
            row=self._row(con)
            pending=con.execute("SELECT 1 FROM provider_usage WHERE provider=? AND status='reserved'",(PROVIDER,)).fetchone()
            if row['value']['status']=='started' and not pending:
                self.management._update(con,row,dict(row['value'],status='completed'))
                self.management._audit(con,'identity_gateway',self.identity,'identity_rehearsal_complete',detail={'synthetic':True})

    def summary(self)->dict:
        with self.management.connect() as con:
            row=self._row(con)
            calls=con.execute('SELECT status FROM provider_usage WHERE provider=? AND run_id=?',
                (PROVIDER,self.identity)).fetchall()
        status='needs_reconciliation' if any(r['status']=='reserved' for r in calls) else row['value']['status']
        return dict(execution_id=self.identity,scope_hash=row['value']['scope_hash'],status=status,
            requests=len(calls),max_requests=5,synthetic=True,live_authorization=False)


class _ResearcherTrialFlow(WecomFlow):
    def check_member(self,userid):
        row=self.management.get(self.expected_employee_id)['value']
        if (row['role']!='researcher' or not row['enabled'] or row['issuer']!=self.config.issuer or
            row['subject'].lower()!=member_id(dict(errcode=0,userid=userid))):raise ApiError('trial_member_rejected',401)
        super().check_member(userid)


def create_rehearsal_app(management,config,gateway,gate:IdentityTrial)->FastAPI:
    """Only inert wire admitted. No environment switch can admit a real gateway.

    No browser redirect to an external login page is emitted during rehearsal.
    A future approved composition must separately implement that live handoff.
    """
    if (type(gateway) is not ServerWecomGateway or type(gateway.transport) is not OfflineWecomTransport or
        gateway.attempt_guard is not gate or gate.management is not management or not gateway.matches(config)):
        raise ApiError('live_trial_not_admitted',503)
    with management.connect() as con:
        row=gate._row(con);gate._validate(row,con)
        if row['value']['scope']['config_hash']!=fingerprint(config.model_dump()):raise ApiError('trial_scope_invalid',403)
    flow=_ResearcherTrialFlow(management,config,gateway)
    flow.expected_employee_id=row['value']['scope']['employee_id']
    target=urlsplit(config.redirect_uri);origin=f'https://{target.netloc}'
    if target.path!='/v1/auth/wecom/callback':raise ApiError('trial_callback_invalid',403)
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None);app.state.flow=flow

    @app.middleware('http')
    async def secure_origin(request:Request,call_next):
        if (request.url.scheme!='https' or request.headers.get('host')!=target.netloc or
            any(k in request.headers for k in ('forwarded','x-forwarded-host','x-forwarded-proto','x-forwarded-for'))):
            response=JSONResponse({'error':'trusted_https_required'},status_code=403)
        elif request.method=='POST' and request.headers.get('origin')!=origin:
            response=JSONResponse({'error':'origin_rejected'},status_code=403)
        else:
            try:response=await call_next(request)
            except Exception:response=JSONResponse({'error':'identity_trial_failed'},status_code=500)
        response.headers.update({'Cache-Control':'no-store','Pragma':'no-cache','Referrer-Policy':'no-referrer',
            'X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; form-action 'self'"})
        return response

    @app.exception_handler(ApiError)
    async def denied(request,exc):return JSONResponse({'error':exc.code},status_code=exc.status)

    @app.get('/health')
    def health():return dict(status='isolated_identity_rehearsal',production_access=False,live_enabled=False)

    @app.get('/v1/auth/wecom/start',response_class=HTMLResponse)
    def start():
        gate.start_browser();_,cookie,browser=flow.start()
        response=HTMLResponse('<!doctype html><meta charset="utf-8"><p>Isolated identity rehearsal. External login is disabled.</p>')
        response.set_cookie(cookie,browser,secure=True,httponly=True,samesite='lax',max_age=300,path=target.path)
        return response

    @app.get('/v1/auth/wecom/callback')
    def callback(request:Request):
        pairs=list(request.query_params.multi_items())
        if len(pairs)!=2 or {k for k,v in pairs}!={'state','code'} or any(not 1<=len(v.encode())<=512 for k,v in pairs):
            raise ApiError('invalid_callback',422)
        params=dict(pairs)
        from .service import digest
        cookie='wecom_login_'+digest(params['state'])[:16]
        try:session=flow.complete(params['state'],params['code'],request.cookies.get(cookie))
        except ApiError:gate.stop();raise
        response=JSONResponse({'status':'isolated_authenticated','synthetic':True,'production_access':False})
        response.delete_cookie(cookie,path=target.path,secure=True,httponly=True,samesite='lax')
        response.set_cookie(SESSION_COOKIE,session['access_token'],secure=True,httponly=True,samesite='lax',max_age=3600,path='/')
        return response

    def authenticated(request,recheck=True):
        principal=management.authenticate(request.cookies.get(SESSION_COOKIE,''))
        if not principal or principal.employee_id!=flow.expected_employee_id:raise ApiError('unauthenticated',401)
        if recheck:flow.validate_session(principal)
        return principal

    @app.get('/v1/me')
    def me(request:Request):
        p=authenticated(request)
        return dict(id=p.employee_id,role=p.role,countries=p.countries,synthetic=True)

    @app.get('/v1/identity/admin-probe')
    def admin_probe(request:Request):
        p=authenticated(request)
        with management.connect(True) as con:management._audit(con,p.employee_id,None,'trial_admin_probe','denied')
        if 'administration' not in PERMISSIONS[p.role]:raise ApiError('permission_denied',403)
        raise ApiError('trial_admin_operations_disabled',403)

    @app.post('/v1/auth/logout')
    def logout(request:Request):
        p=authenticated(request,recheck=False);row=management.get(p.employee_id)
        management.logout(p,'trial-logout-'+gate.identity,row['revision'],request.cookies[SESSION_COOKIE])
        gate.complete_rehearsal()
        response=JSONResponse({'revoked':True})
        response.delete_cookie(SESSION_COOKIE,path='/',secure=True,httponly=True,samesite='lax')
        return response

    return app
