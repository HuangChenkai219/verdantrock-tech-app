"""Read-only offline runtime comparison: no DNS, sockets or external HTTP."""
from __future__ import annotations

import os
from pathlib import Path
import socket
import sys
from collections.abc import Mapping

import certifi
import requests
import urllib3

PROXY_NAMES = ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'NO_PROXY',
               'http_proxy', 'https_proxy', 'all_proxy', 'no_proxy')
CA_NAMES = ('REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE', 'SSL_CERT_FILE')
NETWORK_NAMES = ('CODEX_SANDBOX_NETWORK_DISABLED', 'CODEX_NETWORK_ACCESS', 'SANDBOX_NETWORK_ACCESS')


def network_permission(environ: Mapping[str, str] | None = None, *, explicitly_authorized: bool = False) -> str:
    """Task authorization cannot override a declared execution-environment ban."""
    env = os.environ if environ is None else environ
    if str(env.get('CODEX_SANDBOX_NETWORK_DISABLED', '')).lower() in {'1', 'true', 'yes'}:
        return 'prohibited'
    if any(str(env.get(n, '')).lower() in {'disabled', 'denied', 'none', 'prohibited'}
           for n in NETWORK_NAMES[1:]):
        return 'prohibited'
    return 'explicitly_authorized' if explicitly_authorized else 'unconfirmed'


def environment_snapshot(*, environ: Mapping[str, str] | None = None) -> dict:
    """Export booleans/versions and interpreter paths, never proxy/credential values."""
    env = os.environ if environ is None else environ
    flags = {}
    for name in NETWORK_NAMES:
        value = env.get(name)
        flags[name] = value if value in {'0', '1', 'true', 'false', 'disabled', 'denied',
            'none', 'prohibited', 'restricted', 'unrestricted'} else ('present_unrecognized' if value else None)
    return dict(python_executable=sys.executable, python_version=sys.version.split()[0],
        prefix=sys.prefix, base_prefix=sys.base_prefix, cwd=str(Path.cwd()),
        base_executable_exists=Path(getattr(sys, '_base_executable', '')).is_file(),
        requests_version=requests.__version__, urllib3_version=urllib3.__version__,
        certifi_version=certifi.__version__, certifi_file_exists=Path(certifi.where()).is_file(),
        proxy_environment_present={n: bool(env.get(n)) for n in PROXY_NAMES},
        ca_environment={n: dict(present=bool(env.get(n)),
            file_exists=Path(env[n]).is_file() if env.get(n) else None) for n in CA_NAMES},
        network_flags=flags, network_permission=network_permission(env),
        requests_request_standard=requests.Session.request.__module__ == 'requests.sessions',
        requests_send_standard=requests.adapters.HTTPAdapter.send.__module__ == 'requests.adapters',
        socket_standard=socket.socket.__module__ == 'socket', network_requests=0)


def compare_environments(first: dict, second: dict) -> dict:
    """Compare known evidence keys without echoing arbitrary input values."""
    keys = dict(same_interpreter='python_executable', same_python_version='python_version',
        same_virtual_environment='prefix', same_working_directory='cwd',
        same_requests='requests_version', same_urllib3='urllib3_version', same_certifi='certifi_version',
        same_proxy_presence='proxy_environment_present', same_ca_presence='ca_environment',
        same_declared_network_policy='network_flags')
    return {name: key in first and key in second and first[key] == second[key]
            for name, key in keys.items()}
