"""Pinned official self-built-app protocol; live API composition stays closed.

No constructor performs I/O or reads credentials. The production HTTP wire is
implemented here, but cannot be admitted by the current development/API factory.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass,field
import http.client
import json
import logging
import os
import secrets
from threading import Lock
import time
from typing import Callable
from uuid import uuid4

from pydantic import SecretStr
import requests
from requests.adapters import HTTPAdapter

from ..api.auth import ApiError
from ..b2b_sources.acra.network_environment import network_permission
from ..b2b_sources.acra.network_errors import classify_network_error,CATEGORIES
from ..lead_collection.contracts import fingerprint
from .service import digest

ENDPOINTS={
    'gettoken':'https://qyapi.weixin.qq.com/cgi-bin/gettoken',
    'getuserinfo':'https://qyapi.weixin.qq.com/cgi-bin/auth/getuserinfo',
    'member':'https://qyapi.weixin.qq.com/cgi-bin/user/get',
}
SENSITIVE_HTTP=ContextVar('wecom_sensitive_http',default=False)
SAFE_CATEGORIES=CATEGORIES|{'response_received','network_environment_prohibited','unsafe_http_debug',
    'invalid_operation','invalid_parameters','response_origin','http_error','encoding_rejected',
    'content_type_rejected','response_limit','response_deadline','invalid_json','invalid_schema','provider_error'}


class _NoCredentialLogs(logging.Filter):
    def filter(self,record):
        return not SENSITIVE_HTTP.get()


_FILTER=_NoCredentialLogs()


class IdentityGatewayError(ApiError):
    """Only fixed metadata leaves the transport, never raw exceptions/bodies."""
    def __init__(self,category,*,http_status=None,api_code=None,bytes_received=0):
        super().__init__('identity_gateway_failed',401)
        self.category=category if category in SAFE_CATEGORIES else 'transport_error_unknown'
        self.http_status=http_status if type(http_status) is int and 100<=http_status<=599 else None
        self.api_code=api_code if type(api_code) is int and -2147483648<=api_code<=2147483647 else None
        self.bytes_received=min(65536,max(0,bytes_received)) if type(bytes_received) is int else 0


@dataclass(frozen=True)
class IdentityWireResult:
    value:dict=field(repr=False)
    received_bytes:int
    http_status:int=200


class EnvironmentWecomSecret:
    """Reference only. Use the protected server process, not root .env/clients."""
    def __init__(self):
        self.variable='VERDANTROCK_WECOM_APP_SECRET'

    def __call__(self)->SecretStr:
        value=os.environ.get(self.variable,'')
        if (not value or len(value)>1024 or any(c.isspace() or ord(c)<32 for c in value) or
            value.lower() in {'secret','changeme','your_secret','replace_me'}):
            raise ApiError('identity_secret_unconfigured',503)
        return SecretStr(value)


class RequestsWecomTransport:
    """Fixed HTTPS GET endpoints, 32 KiB raw response cap, no redirect/retry.

    No arbitrary URL, header, session or proxy is accepted from clients. The
    system CA/proxy configuration is respected; TLS verification is never off.
    """
    def __init__(self):
        self._session=requests.Session()
        self._wire_lock=Lock()
        self._session.mount('https://',HTTPAdapter(max_retries=0))
        self._session.headers.update({'Accept':'application/json','Accept-Encoding':'identity'})
        self._session.max_redirects=0
        for name in ('urllib3.connectionpool','urllib3.util.retry','urllib3.poolmanager','requests.sessions'):
            logger=logging.getLogger(name)
            if _FILTER not in logger.filters:logger.addFilter(_FILTER)

    def check_ready(self):
        if network_permission()=='prohibited':raise IdentityGatewayError('network_environment_prohibited')
        if http.client.HTTPConnection.debuglevel or http.client.HTTPSConnection.debuglevel or os.environ.get('SSLKEYLOGFILE'):
            raise IdentityGatewayError('unsafe_http_debug')

    def get(self,operation:str,params:dict)->IdentityWireResult:
        # requests.Session is shared by staff request threads; serialize its
        # mutable session state instead of relying on adapter pool behavior.
        with self._wire_lock:return self._get(operation,params)

    def _get(self,operation:str,params:dict)->IdentityWireResult:
        self.check_ready()
        if operation not in ENDPOINTS:raise IdentityGatewayError('invalid_operation')
        expected={'gettoken':{'corpid','corpsecret'},'getuserinfo':{'access_token','code'},
            'member':{'access_token','userid'}}[operation]
        if set(params)!=expected:raise IdentityGatewayError('invalid_parameters')
        response=None;size=0;status=None;marker=SENSITIVE_HTTP.set(True)
        try:
            started=time.monotonic()
            response=self._session.get(ENDPOINTS[operation],params=params,timeout=(5,10),
                allow_redirects=False,stream=True,verify=True)
            status=response.status_code
            if response.url.split('?',1)[0]!=ENDPOINTS[operation]:raise IdentityGatewayError('response_origin',http_status=status)
            if status!=200:raise IdentityGatewayError('http_error',http_status=status)
            if response.headers.get('Content-Encoding','identity').lower() not in {'','identity'}:
                raise IdentityGatewayError('encoding_rejected',http_status=status)
            if response.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json':
                raise IdentityGatewayError('content_type_rejected',http_status=status)
            length=response.headers.get('Content-Length')
            if length and (not length.isdigit() or int(length)>32768):raise IdentityGatewayError('response_limit',http_status=status)
            pieces=[]
            for chunk in response.raw.stream(512,decode_content=False):
                size+=len(chunk)
                if size>32768:raise IdentityGatewayError('response_limit',http_status=status,bytes_received=size)
                if time.monotonic()-started>15:raise IdentityGatewayError('response_deadline',http_status=status,bytes_received=size)
                pieces.append(chunk)
            try:
                def unique(pairs):
                    result={}
                    for key,value in pairs:
                        if key in result:raise ValueError('duplicate_key')
                        result[key]=value
                    return result
                value=json.loads(b''.join(pieces).decode('utf-8'),object_pairs_hook=unique,
                    parse_constant=lambda _: (_ for _ in ()).throw(ValueError('invalid_constant')))
                if not isinstance(value,dict):raise ValueError('object_required')
            except (ValueError,UnicodeError,RecursionError):
                raise IdentityGatewayError('invalid_json',http_status=status,bytes_received=size) from None
            return IdentityWireResult(value,size,status)
        except IdentityGatewayError:
            raise
        except Exception as exc:
            diagnostic=classify_network_error(exc,http_status=status)
            raise IdentityGatewayError(diagnostic['category'],http_status=status,bytes_received=size) from None
        finally:
            try:
                if response is not None:response.close()
            finally:SENSITIVE_HTTP.reset(marker)

    def close(self):
        self._session.close()


class OfflineWecomTransport:
    """Inert official-shape responses, shared by tests and local rehearsals."""
    def __init__(self):
        self.codes={};self.members={};self.calls=[]
        self._token=secrets.token_urlsafe(40)

    def register_login(self,code,identity,member):
        self.codes[digest(code)]=dict(identity)
        if isinstance(identity.get('userid'),str):self.members[identity['userid'].lower()]=dict(member)

    register=register_login

    def get(self,operation,params):
        self.calls.append(dict(operation=operation,synthetic=True))
        if operation=='gettoken':value=dict(errcode=0,access_token=self._token,expires_in=7200)
        elif operation=='getuserinfo':value=self.codes.pop(digest(params['code']),dict(errcode=40029))
        elif operation=='member':value=dict(self.members.get(params['userid'].lower(),dict(errcode=60111)))
        else:raise IdentityGatewayError('invalid_operation')
        return IdentityWireResult(value,len(json.dumps(value).encode()))


class ServerWecomGateway:
    """Official application-token chain binds UserID to the configured CorpID.

    getuserinfo does NOT echo CorpID. Its trust comes from the configured
    CorpID+app Secret token issued by the pinned official HTTPS endpoint.
    """
    def __init__(self,config,secret_source:Callable[[],SecretStr],transport,*,clock=time.monotonic,attempt_guard=None):
        if type(transport) not in {RequestsWecomTransport,OfflineWecomTransport}:raise ApiError('identity_transport_untrusted',503)
        self._config_hash=fingerprint(config.model_dump());self._config=config.model_copy(deep=True)
        self._secret_source=secret_source;self.transport=transport;self.clock=clock
        self._token=None;self._expires=0;self._lock=Lock();self.receipts=[];self.audit=None
        self.attempt_guard=attempt_guard

    @property
    def token_cached(self):
        return self._token is not None and self.clock()<self._expires

    def matches(self,config):
        return fingerprint(config.model_dump())==self._config_hash

    def invalidate(self):
        with self._lock:self._token=None;self._expires=0

    def _call(self,operation,params):
        # The trusted composition can reserve a bounded identity trial attempt
        # before any wire call. It never receives credentials or request URLs.
        reservation=self.attempt_guard.reserve(operation) if self.attempt_guard is not None else None
        start=time.monotonic();request_id=str(uuid4());wire=None;error=None
        try:
            wire=self.transport.get(operation,params)
            code=wire.value.get('errcode')
            if type(code) is not int or not -2147483648<=code<=2147483647:
                raise IdentityGatewayError('invalid_schema',http_status=wire.http_status,bytes_received=wire.received_bytes)
            if code!=0:
                raise IdentityGatewayError('provider_error',http_status=wire.http_status,api_code=code,bytes_received=wire.received_bytes)
            return wire.value
        except IdentityGatewayError as exc:
            error=exc;raise
        except Exception:
            error=IdentityGatewayError('transport_error_unknown');raise error from None
        finally:
            # A process-stop BaseException must keep propagating. Journal the
            # unknown attempt without dereferencing a nonexistent response.
            if wire is None and error is None:error=IdentityGatewayError('transport_error_unknown')
            receipt=dict(request_id=request_id,operation=operation,synthetic=type(self.transport) is OfflineWecomTransport,
                elapsed_seconds=round(time.monotonic()-start,4),http_status=error.http_status if error else wire.http_status,
                response_bytes=error.bytes_received if error else wire.received_bytes,
                category=error.category if error else 'response_received',api_code=error.api_code if error else 0)
            self.receipts.append(receipt);self.receipts=self.receipts[-1000:]
            if self.attempt_guard is not None:self.attempt_guard.finish(reservation,receipt)
            if self.audit is not None:self.audit(receipt)

    def _access_token(self):
        with self._lock:
            if self.token_cached:return self._token.get_secret_value()
            if type(self.transport) is RequestsWecomTransport:self.transport.check_ready()
            secret=self._secret_source()
            if type(secret) is not SecretStr or not secret.get_secret_value():raise ApiError('identity_secret_unconfigured',503)
            value=self._call('gettoken',dict(corpid=self._config.corp_id,corpsecret=secret.get_secret_value()))
            token=value.get('access_token');ttl=value.get('expires_in')
            if (not isinstance(token,str) or not 1<=len(token.encode())<=512 or
                any(c.isspace() or ord(c)<32 for c in token) or type(ttl) is not int or not 1<=ttl<=86400):
                raise ApiError('identity_token_schema',401)
            self._token=SecretStr(token);self._expires=self.clock()+ttl-min(60,ttl/2)
            return token

    def _checked(self,config,operation,arguments):
        if not self.matches(config):raise ApiError('identity_config_changed',401)
        token=self._access_token()
        try:return self._call(operation,dict(access_token=token,**arguments))
        except IdentityGatewayError as exc:
            # Clear conservatively for ANY API error. Do not replay a code;
            # a later independent login may obtain a fresh application token.
            self.invalidate();raise exc from None

    def exchange(self,config,code):
        from .wecom import member_id
        if not isinstance(code,str) or not 1<=len(code.encode())<=512:raise ApiError('unauthenticated',401)
        value=self._checked(config,'getuserinfo',dict(code=code))
        return dict(errcode=0,userid=member_id(value))

    def member(self,config,userid):
        from .wecom import member_id
        user=member_id(dict(errcode=0,userid=userid))
        value=self._checked(config,'member',dict(userid=user))
        if member_id(value)!=user or type(value.get('status')) is not int or value['status']!=1:
            raise ApiError('unauthenticated',401)
        return dict(errcode=0,userid=user,status=1)


def isolated_gateway(value):
    return type(value) is ServerWecomGateway and type(value.transport) is OfflineWecomTransport
