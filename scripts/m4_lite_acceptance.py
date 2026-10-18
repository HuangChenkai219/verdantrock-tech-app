"""Bounded local desktop-readiness evidence; never authorizes production or providers."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
REQUIRED_CHECKS = ('local_data_api', 'synthetic_business_e2e', 'worker_schedule_checkpoint',
                   'provider_reconciliation', 'core_tests', 'production_fail_closed',
                   'historical_integrity', 'desktop_contract')


def evaluate(checks, issues, *, external_http_requests=0, formal_databases_unchanged=True):
    blocking = [i['id'] for i in issues if i['severity'] == 'P0' and not
                (i.get('safely_isolated') is True and i.get('isolation_verified') is True
                 and i.get('feature_enabled') is False)]
    if external_http_requests:
        blocking.append('unauthorized_external_http')
    if not formal_databases_unchanged:
        blocking.append('formal_data_changed')
    missing = [name for name in REQUIRED_CHECKS if checks.get(name) is not True]
    return dict(desktop_status='BLOCKED_BY_P0' if blocking else
                (None if missing else 'READY_FOR_DESKTOP_SHELL'),
                assessment_state='blocked' if blocking else ('incomplete' if missing else 'complete'),
                production_ready=False, deferred_status='DEFERRED_NON_GATING' if issues and not blocking else None,
                blocking_issue_ids=blocking, missing_checks=missing, checks=checks)


def hashes():
    return {name: hashlib.sha256((ROOT/'data'/name).read_bytes()).hexdigest()
            for name in ('leads.sqlite3', 'osm_leads.sqlite3', 'acra_tasks.sqlite3')}


def child(directory, port, locked):
    import m3_offline_tests  # installs external DNS/socket/requests denial
    import uvicorn
    from verdantrock_leads.api.app import create_app
    from verdantrock_leads.api.contracts import ApiSettings
    from verdantrock_leads.api.auth import DevelopmentIdentity
    if locked:
        app = create_app(ApiSettings(port=port))
    else:
        settings = ApiSettings.model_validate_json((directory/'settings.json').read_text())
        identities = [DevelopmentIdentity.model_validate(v) for v in
                      json.loads((directory/'identities.json').read_text())]
        app = create_app(settings, identities=identities)
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port,
        access_log=False, log_level='error', proxy_headers=False, server_header=False))
    # Local operator stop file, not an unauthenticated HTTP shutdown endpoint.
    def stop():
        while not (directory/'stop').exists():
            time.sleep(.1)
        server.should_exit = True
    threading.Thread(target=stop, daemon=True).start()
    server.run()


def probe():
    import m3_offline_tests
    import httpx
    from m3_prepare_local import prepare
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    before = hashes()
    directory = ROOT/'data/test_tmp'/('m4_lite_'+str(uuid4()))
    def free_port():
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            return sock.getsockname()[1]
    port = free_port()
    prepare(directory, port=port)
    sessions = json.loads((directory/'dev-sessions.json').read_text())['tokens']
    evidence = dict(started_at=datetime.now(timezone.utc).isoformat(), external_http_requests=0,
        existing_real_registry_data=True, new_enterprise_collection=False, operations=[])

    def run_server(locked=False):
        selected_port = free_port() if locked else port
        stop = directory/'stop'
        if stop.exists():
            stop.unlink()  # this new isolated probe's operator file only
        process = subprocess.Popen([sys.executable, '-B', __file__, 'child', '--directory', str(directory),
            '--port', str(selected_port)] + (['--locked'] if locked else []), cwd=ROOT,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        client = httpx.Client(base_url=f'http://127.0.0.1:{selected_port}', trust_env=False,
                              follow_redirects=False, timeout=5)
        try:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError('local_api_start_failed')
                try:
                    if client.get('/v1/health').status_code == 200:
                        return process, client
                except httpx.ConnectError:
                    pass
                time.sleep(.1)
            raise RuntimeError('local_api_start_timeout')
        except BaseException:
            stop.touch(); process.wait(timeout=10); client.close()
            raise

    def stop_server(process, client):
        client.close(); (directory/'stop').touch(); process.wait(timeout=10)
        if process.returncode != 0:
            raise RuntimeError('local_api_stop_failed')

    process, client = run_server()
    def request(path, role='researcher', expected=200, method='GET', body=None):
        headers = {'Authorization': 'Bearer '+sessions[role]} if role else {}
        response = client.request(method, path, headers=headers, json=body)
        evidence['operations'].append(dict(method=method, path=path, status=response.status_code,
                                           role=role, expected=expected))
        if response.status_code != expected:
            raise RuntimeError('local_api_unexpected_status: '+path.split('?')[0]+': '+str(response.status_code))
        return response.json()
    try:
        request('/v1/health', role=None)
        schema = request('/openapi.json', role=None)
        evidence['api_paths'] = len(schema['paths'])
        evidence['api_operations'] = sum(k in {'get','post','put','patch','delete'}
            for path in schema['paths'].values() for k in path)
        request('/v1/session')
        rows = request('/v1/leads?country_code=SG&provider=sg_acra&limit=100')['data']['items']
        evidence['registry_records'] = len(rows)
        assert len(rows) == 7
        lead_id = rows[0]['id']
        for path in (f'/v1/leads/{lead_id}', f'/v1/leads/{lead_id}/evidence',
                     f'/v1/leads/{lead_id}/suggestions', f'/v1/leads/{lead_id}/places',
                     '/v1/reviews', '/v1/relationships', '/v1/worker/plans', '/v1/worker/history'):
            request(path)
        request('/v1/worker/logs', role='admin')
        request('/v1/worker/logs', role='researcher', expected=403)
        request('/v1/worker/budget', role='admin')
        for provider in ('osm', 'overture'):
            value = request('/v1/map/places?provider='+provider)
            evidence['sg_'+provider+'_map_places'] = len(value['data']['items'])
        request('/v1/leads', role=None, expected=401)
        request('/v1/leads?country_code=MY', expected=403)
        request('/v1/worker/budget', role='readonly', expected=403)
        request('/v1/worker/plans', method='POST', body={}, expected=403)
        service = LeadCollectionService(directory/'leads.sqlite3', directory/'osm_leads.sqlite3', config_dir=ROOT/'config')
        query = LeadQuery(country_code='SG', provider='sg_acra', limit=100)
        evidence['local_review_export'] = service.export(query, directory/'review.csv', mode='review')
        evidence['local_sales_export'] = service.export(query, directory/'sales.csv', mode='sales')
    finally:
        stop_server(process, client)
    process, client = run_server(locked=True)
    try:
        for role in (None, 'admin'):
            value = request('/v1/leads', role=role, expected=503)
            assert value['error']['code'] == 'production_identity_unconfigured'
        evidence['production_fail_closed'] = True
    finally:
        stop_server(process, client)
    evidence.update(formal_databases_unchanged=hashes() == before,
                    graceful_api_stop=True, completed_at=datetime.now(timezone.utc).isoformat())
    assert evidence['formal_databases_unchanged']
    output = ROOT/'data/diagnostics'/(directory.name+'.json')
    with output.open('x', encoding='utf-8') as stream:
        json.dump(evidence, stream, ensure_ascii=False, indent=2)
    print(json.dumps(dict(status='passed', evidence=str(output), external_http_requests=0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('probe','child'))
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--port', type=int)
    parser.add_argument('--locked', action='store_true')
    args = parser.parse_args()
    if args.command == 'child':
        child(args.directory, args.port, args.locked)
    else:
        probe()
