"""Offline failure descriptions and recovery proposals; never sends HTTP."""
import json
import socket
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit
import requests
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Endpoint(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)
    id: str = Field(pattern=r'^[a-z0-9_-]{1,64}$')
    url: str
    terms_url: str
    use_review: str = Field(pattern=r'^(approved|pending|denied)$')

    @field_validator('url', 'terms_url')
    @classmethod
    def secure(cls, value):
        parts = urlsplit(value)
        if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError('Endpoint requires HTTPS without credentials or query parameters')
        return value


class OnlinePolicy(BaseModel):
    model_config = ConfigDict(extra='forbid', hide_input_in_errors=True)
    endpoints: list[Endpoint] = Field(min_length=1, max_length=10)
    selected_endpoint: str
    backoff_base_seconds: float = Field(default=2, ge=1, le=10)
    max_backoff_seconds: float = Field(default=30, ge=1, le=60)

    @model_validator(mode='after')
    def unique(self):
        if len({x.id for x in self.endpoints}) != len(self.endpoints) or self.selected_endpoint not in {x.id for x in self.endpoints}:
            raise ValueError('Endpoints must be unique and selection explicit')
        if self.max_backoff_seconds < self.backoff_base_seconds:
            raise ValueError('Invalid backoff bounds')
        return self


def choose_endpoint(policy: OnlinePolicy) -> str:
    """An explicitly reviewed endpoint only; no rotation/failover."""
    endpoint = next(x for x in policy.endpoints if x.id == policy.selected_endpoint)
    if endpoint.use_review != 'approved':
        raise ValueError('Endpoint use has not been approved')
    return endpoint.url


def network_code(exception: Exception) -> str:
    """Inspect exception types/causes, never potentially sensitive messages."""
    pending, seen = [exception], set()
    types = []
    while pending and len(seen) < 20:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item)); types.append(item)
        pending.extend(x for x in (item.__cause__, item.__context__, *item.args) if isinstance(x, BaseException))
        reason = getattr(item, 'reason', None)
        if isinstance(reason, BaseException):
            pending.append(reason)
    from urllib3.exceptions import NameResolutionError
    if any(isinstance(x, (socket.gaierror, NameResolutionError)) for x in types):
        return 'network_dns_error'
    if any(isinstance(x, (requests.Timeout, TimeoutError)) for x in types):
        return 'network_timeout'
    if any(isinstance(x, (requests.exceptions.ChunkedEncodingError, ConnectionResetError, BrokenPipeError)) for x in types):
        return 'network_connection_interrupted'
    if any(isinstance(x, requests.ConnectionError) for x in types):
        return 'network_connection_error'
    return 'network_error'


def describe_failure(code: str) -> dict:
    """HTTP status is evidence of failure class, not proof of its root cause."""
    mapping = {
        'api_http_429': ('rate_limited', False, 'Respect quota; obtain a new authorization after checking service policy.'),
        'api_quota': ('rate_limited', False, 'Respect quota; obtain a new authorization after checking service policy.'),
        'api_http_500': ('server_error', True, 'Server returned 500; internal cause unknown. Plan a bounded retry only with new authorization.'),
        'api_http_502': ('upstream_error', True, 'Gateway returned 502; upstream cause unknown.'),
        'api_http_503': ('service_unavailable', True, 'Service returned 503; capacity/maintenance cause unconfirmed.'),
        'api_http_504': ('upstream_timeout', True, 'Gateway returned 504; underlying timeout cause unknown. Consider a smaller new task or local extract.'),
        'api_http_403': ('access_denied', False, 'Check endpoint terms and access restrictions; do not rotate endpoints.'),
        'api_access_denied': ('access_denied', False, 'Check endpoint terms and access restrictions; do not rotate endpoints.'),
        'network_dns_error': ('dns_error', True, 'Check DNS/network configuration offline before a newly authorized task.'),
        'network_timeout': ('timeout', True, 'Check timeout and scope; timeout does not prove the area is empty.'),
        'network_connection_interrupted': ('connection_interrupted', True, 'Incomplete response; preserve unfinished scope.'),
        'network_connection_error': ('connection_error', True, 'Connection failed; detailed cause unconfirmed.'),
    }
    category, retryable, advice = mapping.get(code, ('unknown', False, 'Reliable typed error or HTTP evidence is unavailable.'))
    safe_code = code if code in mapping else 'unknown'
    return dict(error_code=safe_code, category=category, retryable_by_policy=retryable,
                data_available=False, full_coverage=False, company_count=None, advice=advice)


def recovery_proposal(failed: dict, mode: str) -> dict:
    """A new *unapproved* plan never consumes/reuses a historical task marker."""
    if failed.get('provider_id') != 'osm' or failed.get('status') not in {'failed', 'stopped', 'cancelled', 'incomplete'} or mode not in {'online', 'local'}:
        raise ValueError('An unfinished OSM task and explicit mode are required')
    config = json.loads(failed.get('configuration_json') or '{}')
    return dict(task_id=str(uuid.uuid4()), parent_task_id=failed.get('task_id'),
        generated_at=datetime.now(timezone.utc).isoformat(), historical_failure_at=failed.get('ended_at'),
        failure=describe_failure(failed.get('error_code', 'unknown')), geographic_scope=config.get('geographic_scope', {}),
        mode=mode, status='awaiting_new_authorization' if mode == 'online' else 'awaiting_local_manifest',
        maximum_requests=1 if mode == 'online' else 0, authorized=False, automatic_endpoint_rotation=False)
