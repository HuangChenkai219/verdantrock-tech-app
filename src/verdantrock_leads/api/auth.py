"""Opaque expiring development identities. Production authentication is unconfigured.

Only trusted server configuration assigns roles and country scope. Tokens never
encode a client-selected role and are never a production identity provider.
"""
from datetime import datetime, timezone
import hashlib
import hmac
from typing import Literal
from pydantic import Field
from ..b2b_sources.models import SafeModel


class Principal(SafeModel):
    employee_id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,100}$')
    role: Literal['admin','researcher','sales','readonly']
    countries: list[str] = Field(min_length=1,max_length=50)


class DevelopmentIdentity(SafeModel):
    token_sha256: str = Field(pattern=r'^[a-f0-9]{64}$',repr=False)
    principal: Principal
    expires_at: datetime


PERMISSIONS = {
    'admin': {'read','review','acra_candidate_review','sales_review','tasks_read','tasks_write','budget','administration','approval_request'},
    'researcher': {'read','review','tasks_read','approval_request'},
    'sales': {'read'},
    'readonly': {'read'},
}


def authenticate(token: str, identities: list[DevelopmentIdentity]) -> Principal | None:
    if not 32 <= len(token) <= 256:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc)
    for identity in identities:
        if hmac.compare_digest(digest, identity.token_sha256) and now < identity.expires_at:
            return identity.principal
    return None


class ApiError(Exception):
    def __init__(self, code: str, status: int):
        self.code, self.status = code, status
        super().__init__(code)
