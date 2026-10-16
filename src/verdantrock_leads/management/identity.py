"""Trusted validated-identity seam. No JWT/IdP validation is claimed here.

First release selects WeCom self-built app login, with CorpID/UserID mapping.
OIDC authorization code + PKCE remains an extension, not a WeCom assumption.
Included gateways are isolated fixtures. Production authentication is closed.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from threading import Lock
from typing import Protocol

from ..api.auth import ApiError


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str


class IdentityAdapter(Protocol):
    development_only: bool
    issuer: str
    def consume(self, code: str) -> VerifiedIdentity: ...


class FixtureIdentityAdapter:
    """Server/test harness registers grants. No HTTP grant-minting endpoint."""
    development_only = True
    issuer = 'https://identity.example.invalid/isolated'

    def __init__(self):
        self._grants = {}
        self._lock = Lock()

    def register(self, code: str, identity: VerifiedIdentity):
        if identity.issuer!=self.issuer or len(code)<32: raise ValueError('fixture_identity_only')
        with self._lock:
            self._grants[hashlib.sha256(code.encode()).hexdigest()]=(identity,
                datetime.now(timezone.utc)+timedelta(minutes=5))

    def consume(self, code: str) -> VerifiedIdentity:
        with self._lock:
            grant=self._grants.pop(hashlib.sha256(code.encode()).hexdigest(),None)
        if grant is None or grant[1]<=datetime.now(timezone.utc): raise ApiError('unauthenticated',401)
        return grant[0]
