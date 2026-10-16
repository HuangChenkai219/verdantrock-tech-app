"""PKCE coordinator with a trusted token-verifier seam, no network implementation.

An actual gateway must use a reviewed OIDC/JWT library and verified issuer/JWKS.
Only the preloaded, inert gateway below is currently accepted. Production is closed.
"""
import base64
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
import hashlib
import hmac
import secrets
from threading import Lock
from urllib.parse import urlencode,urlsplit
from typing import Protocol

from pydantic import Field,model_validator
from ..api.auth import ApiError
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import fingerprint
from .identity import VerifiedIdentity
from .service import digest,stamp


def challenge(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')


class OidcSettings(SafeModel):
    issuer: str = Field(max_length=300)
    authorization_endpoint: str = Field(max_length=500)
    token_endpoint: str = Field(max_length=500)
    client_id: str = Field(min_length=1,max_length=120)
    redirect_uri: str = Field(max_length=500)

    @model_validator(mode='after')
    def origins(self):
        issuer=urlsplit(self.issuer)
        if issuer.scheme!='https' or not issuer.hostname or issuer.username or issuer.password or issuer.query or issuer.fragment:
            raise ValueError('invalid_oidc_issuer')
        for value in (self.authorization_endpoint,self.token_endpoint):
            url=urlsplit(value)
            if url.scheme!='https' or url.netloc!=issuer.netloc or url.query or url.fragment or url.username or url.password:
                raise ValueError('unapproved_oidc_endpoint')
        redirect=urlsplit(self.redirect_uri)
        if (redirect.username or redirect.password or redirect.fragment or redirect.query or
            not (redirect.scheme=='https' and redirect.hostname or
                redirect.scheme=='http' and redirect.hostname in {'127.0.0.1','::1'})):
            raise ValueError('invalid_redirect_uri')
        return self


@dataclass(frozen=True)
class ValidatedIdentityToken:
    issuer: str
    subject: str
    audience: list[str]
    nonce: str
    issued_at: datetime
    expires_at: datetime


class OidcGateway(Protocol):
    """Exchange code once, validate signature/algorithm/JWKS, then return claims."""
    def exchange(self,config:OidcSettings,code:str,verifier:str)->ValidatedIdentityToken: ...


class OfflineOidcGateway:
    def __init__(self):
        self.grants={};self.lock=Lock()

    def register(self,code,expected_challenge,token):
        if type(token) is not ValidatedIdentityToken: raise ValueError('validated_token_required')
        with self.lock: self.grants[digest(code)]=(expected_challenge,token)

    def exchange(self,config,code,verifier):
        with self.lock: grant=self.grants.pop(digest(code),None)
        if not grant or not hmac.compare_digest(grant[0],challenge(verifier)): raise ApiError('unauthenticated',401)
        return grant[1]


class OidcFlow:
    def __init__(self,management,config:OidcSettings,gateway):
        if type(gateway) is not OfflineOidcGateway: raise ApiError('production_identity_unconfigured',503)
        self.management,self.config,self.gateway=management,config,gateway
        self.pending={};self.lock=Lock()

    def start(self):
        state=secrets.token_urlsafe(40);nonce=secrets.token_urlsafe(40);verifier=secrets.token_urlsafe(64)
        expires=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
        with self.lock,self.management.connect(True) as con:
            self.pending={k:v for k,v in self.pending.items() if v['expires_at']>stamp()}
            if len(self.pending)>=64: raise ApiError('login_rate_limit',429)
            row=self.management._insert(con,'identity_transaction','pending',dict(state_hash=digest(state),
                nonce_hash=digest(nonce),expires_at=expires,config_hash=fingerprint(self.config.model_dump()),consumed=False))
            self.pending[digest(state)]=dict(id=row['id'],nonce=nonce,verifier=verifier,expires_at=expires)
        url=self.config.authorization_endpoint+'?'+urlencode(dict(response_type='code',client_id=self.config.client_id,
            redirect_uri=self.config.redirect_uri,scope='openid profile',state=state,nonce=nonce,
            code_challenge=challenge(verifier),code_challenge_method='S256'))
        return dict(authorization_url=url,expires_in=300,development_only=True,production_auth_configured=False)

    def complete(self,state,code):
        with self.lock: pending=self.pending.pop(digest(state),None)
        if not pending or pending['expires_at']<=stamp(): raise ApiError('unauthenticated',401)
        with self.management.connect(True) as con:
            row=self.management.get(pending['id'],con=con);v=row['value']
            if v['consumed'] or v['config_hash']!=fingerprint(self.config.model_dump()): raise ApiError('unauthenticated',401)
            self.management._update(con,row,dict(v,consumed=True))
        try:
            token=self.gateway.exchange(self.config,code,pending['verifier']);now=datetime.now(timezone.utc)
            if (type(token) is not ValidatedIdentityToken or token.issuer!=self.config.issuer or
                token.audience!=[self.config.client_id] or not token.subject or len(token.subject)>200 or
                not hmac.compare_digest(token.nonce,pending['nonce']) or not token.expires_at.tzinfo or
                not token.issued_at.tzinfo or token.expires_at<=now or token.issued_at>now+timedelta(seconds=30)):
                raise ApiError('unauthenticated',401)
            return self.management.verified_session(VerifiedIdentity(token.issuer,token.subject))
        except Exception:
            with self.management.connect(True) as con: self.management._audit(con,'unknown',None,'oidc_login','denied')
            raise ApiError('unauthenticated',401) from None
