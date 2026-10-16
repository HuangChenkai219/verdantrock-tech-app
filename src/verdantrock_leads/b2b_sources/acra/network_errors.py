"""Typed network evidence only; exception messages and URLs never leave memory."""
from __future__ import annotations

import errno
import socket
import ssl
from collections.abc import Iterator

import requests
import urllib3

CATEGORIES = frozenset({'dns_resolution_failure', 'proxy_connection_failure',
    'tcp_connection_failure', 'tls_verification_failure', 'connect_timeout',
    'read_timeout', 'connection_reset', 'transport_error_unknown'})
STAGES = frozenset({'dns', 'proxy', 'connect', 'tls', 'read', 'unknown'})
OS_CODES = frozenset({errno.EACCES, errno.EPERM, errno.ECONNREFUSED, errno.ECONNRESET,
    errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ETIMEDOUT, 10013, 10054, 10060, 10061,
    10051, 10065})
EVIDENCE = frozenset({'dns_error_type', 'proxy_error_type', 'certificate_error_type',
    'ssl_error_type', 'connect_timeout_type', 'read_timeout_type',
    'new_connection_error_type', 'connection_refused_type', 'connection_reset_type',
    'os_permission_denied', 'os_connect_failure', 'unknown_transport'})


def _causes(error: BaseException) -> Iterator[BaseException]:
    """Bound typed traversal, including urllib3.reason, without reading text."""
    pending = [error]
    seen: set[int] = set()
    while pending and len(seen) < 24:
        item = pending.pop(0)
        if not isinstance(item, BaseException) or id(item) in seen:
            continue
        seen.add(id(item))
        yield item
        for name in ('__cause__', '__context__', 'reason', 'original_error', '_reason'):
            try:
                child = getattr(item, name, None)
            except Exception:
                continue
            if isinstance(child, BaseException):
                pending.append(child)
        pending.extend(x for x in item.args[:8] if isinstance(x, BaseException))


def safe_network_diagnostics(value: object) -> dict:
    """Revalidate fixed keys/enums at each output or persistence boundary."""
    data = value if isinstance(value, dict) else {}
    category = data.get('category')
    category = category if isinstance(category, str) and category in CATEGORIES else 'transport_error_unknown'
    stage = data.get('stage')
    stage = stage if isinstance(stage, str) and stage in STAGES else 'unknown'
    status = data.get('http_status')
    status = status if type(status) is int and 100 <= status <= 599 else None
    os_code = data.get('os_error_code')
    os_code = os_code if type(os_code) is int and os_code in OS_CODES else None
    evidence = data.get('evidence')
    evidence = sorted({x for x in evidence[:24] if isinstance(x, str) and x in EVIDENCE}) if isinstance(evidence, list) else []
    return dict(diagnostic_kind='network_transport', category=category, stage=stage,
                evidence=evidence, os_error_code=os_code, http_status=status,
                http_response_received=status is not None)


def classify_network_error(error: BaseException, *, http_status: int | None = None) -> dict:
    """Broad ConnectionError/SSLError alone never proves DNS/certificate failure."""
    chain = list(_causes(error))
    def has(types):
        return any(isinstance(x, types) for x in chain)
    codes = []
    for item in chain:
        if isinstance(item, OSError) and not isinstance(item, (ssl.SSLError, socket.gaierror)):
            for name in ('winerror', 'errno'):
                code = getattr(item, name, None)
                if type(code) is int and code in OS_CODES:
                    codes.append(code)
    category, stage, evidence = 'transport_error_unknown', 'unknown', []
    if has((requests.exceptions.ProxyError, urllib3.exceptions.ProxyError)):
        category, stage = 'proxy_connection_failure', 'proxy'
        evidence.append('proxy_error_type')
    elif has(ssl.SSLCertVerificationError):
        category, stage = 'tls_verification_failure', 'tls'
        evidence.append('certificate_error_type')
    elif has((socket.gaierror, urllib3.exceptions.NameResolutionError)):
        category, stage = 'dns_resolution_failure', 'dns'
        evidence.append('dns_error_type')
    elif has((requests.ReadTimeout, urllib3.exceptions.ReadTimeoutError)):
        category, stage = 'read_timeout', 'read'
        evidence.append('read_timeout_type')
    elif has(requests.ConnectTimeout) or any(isinstance(x, urllib3.exceptions.ConnectTimeoutError)
            and not isinstance(x, urllib3.exceptions.NewConnectionError) for x in chain):
        category, stage = 'connect_timeout', 'connect'
        evidence.append('connect_timeout_type')
    elif has(ConnectionResetError) or any(c in {errno.ECONNRESET, 10054} for c in codes):
        category, stage = 'connection_reset', 'read' if http_status is not None else 'unknown'
        evidence.append('connection_reset_type')
    elif has((requests.exceptions.SSLError, urllib3.exceptions.SSLError, ssl.SSLError)):
        stage = 'tls'
        evidence.append('ssl_error_type')
    elif has(ConnectionRefusedError) or any(c in {errno.ECONNREFUSED, errno.ENETUNREACH,
            errno.EHOSTUNREACH, 10061, 10051, 10065} for c in codes):
        category, stage = 'tcp_connection_failure', 'connect'
        evidence.append('connection_refused_type' if has(ConnectionRefusedError) else 'os_connect_failure')
    elif has(urllib3.exceptions.NewConnectionError):
        # Locates connection establishment, without inventing the root cause.
        stage = 'connect'
        evidence.append('new_connection_error_type')
    if any(c in {errno.EACCES, errno.EPERM, 10013} for c in codes):
        evidence.append('os_permission_denied')
    if not evidence:
        evidence.append('unknown_transport')
    return safe_network_diagnostics(dict(category=category, stage=stage, evidence=evidence,
        os_error_code=codes[0] if codes else None, http_status=http_status))
