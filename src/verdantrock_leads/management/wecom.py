"""Self-built corporate QR login preparation, not OIDC or production SSO.

The official browser/login protocol is verified in M3.3. API composition still
admits only inert transports until corporate configuration and live acceptance.
"""
from datetime import datetime,timedelta,timezone
import hmac
import re
import secrets
from threading import Lock
from typing import Protocol
from urllib.parse import urlencode,urlsplit

from pydantic import Field,model_validator
from ..api.auth import ApiError
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint
from .identity import VerifiedIdentity
from .service import digest,stamp


class WecomSettings(SafeModel):
    corp_id: str = Field(pattern=r'^[A-Za-z0-9_-]{3,80}$')
    agent_id: str = Field(pattern=r'^[0-9]{1,20}$')
    redirect_uri: str = Field(max_length=500)

    @model_validator(mode='after')
    def trusted_callback(self):
        value=urlsplit(self.redirect_uri)
        if (value.scheme!='https' or not value.hostname or value.username or value.password or
            value.query or value.fragment or value.port not in {None,443}):
            raise ValueError('trusted_https_callback_required')
        return self

    @property
    def issuer(self):
        # Internal namespaced key, NOT a claim that WeCom offers OIDC discovery.
        return 'https://work.weixin.qq.com/corp/'+self.corp_id


class WecomGateway(Protocol):
    """Trusted server: app token -> auth/getuserinfo -> user/get.

    A live implementation must pin official hosts, bound time/size, suppress
    query/access logs (tokens and codes are query parameters), verify TLS, and
    use server-only secrets. No automatic retry of code exchange is allowed.
    """
    def exchange(self,config:WecomSettings,code:str)->dict: ...
    def member(self,config:WecomSettings,userid:str)->dict: ...


class OfflineWecomGateway:
    """Server-registered test fixtures only, never contacts corporate APIs."""
    def __init__(self):
        self.grants={};self.members={};self.lock=Lock()

    def register(self,code,identity,member):
        with self.lock:
            self.grants[digest(code)]=dict(identity)
            if isinstance(identity.get('userid'),str):self.members[identity['userid'].lower()]=dict(member)

    def exchange(self,config,code):
        with self.lock: result=self.grants.pop(digest(code),None)
        if result is None:raise ApiError('unauthenticated',401)
        return result

    def member(self,config,userid):
        with self.lock: return dict(self.members.get(userid.lower(),{}))


def member_id(value):
    """Official 1–64 byte ASCII, case-insensitive corporate account identifier."""
    if (not isinstance(value,dict) or type(value.get('errcode')) is not int or value['errcode']!=0 or
        not isinstance(value.get('userid'),str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_@.\-]{0,63}',value['userid'])):
        raise ApiError('unauthenticated',401)
    return value['userid'].lower()


class WecomFlow:
    def __init__(self,management,config:WecomSettings,gateway):
        from .wecom_gateway import isolated_gateway
        if type(gateway) is not OfflineWecomGateway and not isolated_gateway(gateway):raise ApiError('production_identity_unconfigured',503)
        if isolated_gateway(gateway):
            if not gateway.matches(config):raise ApiError('identity_config_changed',401)
            gateway.audit=management.identity_http_audit
        self.management,self.config,self.gateway=management,config,gateway
        self.pending={};self.lock=Lock()

    def start(self):
        state=secrets.token_urlsafe(40);browser=secrets.token_urlsafe(40)
        expires=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
        hashed=digest(state);cookie='wecom_login_'+hashed[:16]
        with self.lock,self.management.connect(True) as con:
            self.pending={k:v for k,v in self.pending.items() if v['expires_at']>stamp()}
            if len(self.pending)>=64:raise ApiError('login_rate_limit',429)
            row=self.management._insert(con,'wecom_transaction','pending',dict(state_hash=hashed,
                browser_hash=digest(browser),expires_at=expires,config_hash=fingerprint(self.config.model_dump()),consumed=False))
            self.pending[hashed]=dict(id=row['id'],browser_hash=digest(browser),expires_at=expires)
        url='https://login.work.weixin.qq.com/wwlogin/sso/login?'+urlencode(dict(
            login_type='CorpApp',appid=self.config.corp_id,agentid=self.config.agent_id,redirect_uri=self.config.redirect_uri,state=state))
        return dict(authorization_url=url,expires_in=300,synthetic=True,development_only=True,
            production_auth_configured=False,protocol_status='official_protocol_verified_live_pending'),cookie,browser

    def check_member(self,userid):
        userid=member_id(dict(errcode=0,userid=userid))
        value=self.gateway.member(self.config,userid)
        if member_id(value)!=userid or type(value.get('status')) is not int or value['status']!=1:
            raise ApiError('unauthenticated',401)

    def complete(self,state,code,browser):
        hashed=digest(state)
        with self.lock:
            pending=self.pending.get(hashed)
            if (not pending or pending['expires_at']<=stamp() or not browser or
                not hmac.compare_digest(pending['browser_hash'],digest(browser))):
                raise ApiError('unauthenticated',401)
            self.pending.pop(hashed)
        try:
            if len(code.encode())>512:raise ApiError('unauthenticated',401)
            with self.management.connect(True) as con:
                row=self.management.get(pending['id'],con=con);v=row['value']
                if v['consumed'] or v['config_hash']!=fingerprint(self.config.model_dump()):raise ApiError('unauthenticated',401)
                self.management._update(con,row,dict(v,consumed=True))
                # Consume before exchange; uncertain code exchanges cannot retry.
                self.management._insert(con,'wecom_code','identity',dict(consumed=True),
                    fingerprint(dict(corp=self.config.corp_id,agent=self.config.agent_id,code_hash=digest(code))))
            userid=member_id(self.gateway.exchange(self.config,code))
            self.check_member(userid)
            return self.management.wecom_verified_session(VerifiedIdentity(self.config.issuer,userid))
        except Exception:
            with self.management.connect(True) as con:self.management._audit(con,'unknown',None,'wecom_login','denied')
            raise ApiError('unauthenticated',401) from None

    def validate_session(self,principal):
        """Fresh inert membership check on every API use; no stale allow cache.

        Live deployment must approve a bounded recheck strategy or verified
        membership events before enabling access. No live check is wired now.
        """
        row=self.management.get(principal.employee_id);value=row['value']
        try:
            if value['issuer']!=self.config.issuer:raise ApiError('unauthenticated',401)
            self.management.wecom_identity(VerifiedIdentity(self.config.issuer,value['subject']))
            self.check_member(value['subject'])
        except Exception:
            with self.management.connect(True) as con:
                con.execute('UPDATE sessions SET revoked=1 WHERE employee_id=?',(row['id'],))
                self.management._audit(con,row['id'],row['id'],'wecom_membership','denied')
            raise ApiError('unauthenticated',401) from None
