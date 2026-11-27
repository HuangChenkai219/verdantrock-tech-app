"""Task 5.2.2: prepare offline, execute once, verify history without enterprise writes."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from requests import Request

from task5_acceptance import digest, table_hashes
from task5_2_live_acceptance import authorize_scope, context, integrity, save_new

from verdantrock_leads.b2b_sources.acra.cli import preflight
from verdantrock_leads.b2b_sources.acra.diagnostic import (
    NoSortDiagnosticAuthorization, diagnostic_plan, execute_diagnostic)
from verdantrock_leads.b2b_sources.acra.models import DatasetSchema
from verdantrock_leads.b2b_sources.acra.service import config_hash
from verdantrock_leads.environment import read_credential
from verdantrock_leads.storage import make_engine


ROOT = Path('data/diagnostics')
BASE = ROOT / 'task5_2_2_live_baseline.json'
GUARD = ROOT / 'task5_2_2_live_claimed.json'
RESULT = ROOT / 'task5_2_2_live_result.json'
FINAL = ROOT / 'task5_2_2_live_integrity.json'
REPORT = Path('TASK5_2_2_ACCEPTANCE_REPORT.md')


def protected_files() -> dict[str, str]:
    files = [*Path('config').glob('*.yaml'), *Path('data/authorizations').glob('*.json'),
             *ROOT.glob('*.json'), *Path('.').glob('TASK*_REPORT.md')]
    return {str(path): digest(path) for path in files
            if path not in {BASE, GUARD, RESULT, FINAL, REPORT}}


def backup(path: Path, identity: str) -> str:
    """Create a fresh, verified SQLite backup without replacing any prior file."""
    dest = path.parent / 'backups' / f'task5_2_2_before_{identity}_{path.name}'
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('xb'):
        pass
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as source:
        with sqlite3.connect(dest) as target:
            source.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('backup_integrity_failed')
    return str(dest)


def schema_and_preflight():
    app, config, main, osm = context()
    authorize_scope(config)
    prior = json.loads((ROOT / 'task5_2_1_live_baseline.json').read_text(encoding='utf-8'))
    schema = DatasetSchema.model_validate(prior['schema'])
    old_plan = prior['plan']
    plan = diagnostic_plan(config, schema, sort_enabled=False)
    old_params = old_plan['parameters']
    params = plan['parameters']
    if (old_plan['config_hash'] != config_hash(config)
            or old_params.get('sort') != 'c_322p00t869opgquhk4es1e16t asc'
            or params != {key: value for key, value in old_params.items() if key != 'sort'}
            or plan['config_hash'] == old_plan['config_hash']
            or plan['request_hash'] == old_plan['request_hash']):
        raise ValueError('request_parameter_delta_invalid')
    if (set(params) != {'resource_id', 'fields', 'filters', 'limit', 'offset'}
            or params['resource_id'] != 'd_c0650f23e94c42e7a20921f4c5b75c24'
            or len(params['fields'].split(',')) != 9
            or json.loads(params['filters']) != {'c_7t001n9rq4ae7j4jg7a6mr8eq': '23951'}
            or params['limit'] != 1 or params['offset'] != 0
            or any(value is None or value == '' for value in params.values())):
        raise ValueError('request_scope_invalid')
    prepared = Request('GET', plan['endpoint'], params=params).prepare()
    query = parse_qs(urlsplit(prepared.url).query, keep_blank_values=True)
    if (prepared.body is not None or set(query) != set(params)
            or any(values != [str(params[key])] for key, values in query.items())
            or 'sort' in query):
        raise ValueError('serialized_query_invalid')
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    checked = preflight(config, main)
    if (not checked['offline_ready'] or checks['central']['revision'] != '0007'
            or checks['osm']['revision'] != 'osm0001'
            or any(value['integrity'] != 'ok' or value['foreign_key_errors'] for value in checks.values())):
        raise ValueError('offline_preflight_failed')
    return app, config, main, osm, schema, plan, checks, checked


def prepare() -> dict:
    if any(path.exists() for path in (BASE, GUARD, RESULT, FINAL, REPORT)):
        raise ValueError('new_diagnostic_evidence_already_exists')
    _, config, main, osm, schema, plan, checks, checked = schema_and_preflight()
    central = table_hashes(main)
    osm_rows = table_hashes(osm)
    counts = {table: len(rows) for table, rows in central.items()}
    expected = {'companies': 5, 'business_locations': 5, 'source_records': 5,
                'provider_identifiers': 38, 'review_queue': 39, 'field_evidence': 33,
                'acra_runs': 2, 'acra_calls': 3, 'acra_candidates': 0,
                'acra_observations': 0, 'acra_actions': 0}
    if (any(counts.get(table) != number for table, number in expected.items())
            or len(osm_rows.get('osm_records', [])) != 27):
        raise ValueError('expected_history_counts_changed')
    identity = uuid4().hex
    authorization = NoSortDiagnosticAuthorization(
        authorization_id='acra_task5_2_2_' + identity,
        actor='Current human user',
        reference=('Explicit Task 5.2.2 authorization: one C/primary SSIC 23951 datastore GET; '
                   'limit=1 offset=0; same nine fields and exact filter; sort omitted; '
                   'no retries, pagination, metadata request or enterprise persistence'),
        issued_at=datetime.now(timezone.utc), config_hash=plan['config_hash'],
        request_hash=plan['request_hash'])
    auth_path = Path('data/authorizations') / (authorization.authorization_id + '.json')
    old_files = protected_files()
    backups = [backup(main, identity), backup(osm, identity)]
    save_new(auth_path, authorization.model_dump(mode='json'))
    snapshot = dict(prepared_at=datetime.now(timezone.utc).isoformat(), network_requests=0,
                    authorization_file=str(auth_path), authorization_hash=digest(auth_path),
                    schema=schema.model_dump(mode='json'), plan=plan, base_config_hash=config_hash(config),
                    central=central, osm=osm_rows, osm_file=digest(osm), protected_files=old_files,
                    checks=checks, preflight=checked, backups=backups)
    save_new(BASE, snapshot)
    return dict(stage='prepared', network_requests=0, authorization_id=authorization.authorization_id,
                authorization_file=str(auth_path), request_hash=plan['request_hash'],
                config_hash=plan['config_hash'], maximum_requests=1, maximum_records=1,
                sort_omitted=True, checks=checks, backups=backups)


def verify(*, persist: bool=False) -> dict:
    before = json.loads(BASE.read_text(encoding='utf-8'))
    _, config, main, osm, _, plan, checks, _ = schema_and_preflight()
    current = table_hashes(main)
    previous = before['central']
    kept = all(not (Counter(rows) - Counter(current.get(table, [])))
               for table, rows in previous.items())
    exact = all(rows == current.get(table) for table, rows in previous.items()
                if table not in {'acra_runs', 'acra_calls'})
    additions = {table: len(current[table]) - len(previous[table])
                 for table in ('acra_runs', 'acra_calls')}
    old_files_kept = all(Path(path).is_file() and digest(path) == old_digest
                         for path, old_digest in before['protected_files'].items())
    auth_file = Path(before['authorization_file'])
    auth_kept = auth_file.is_file() and digest(auth_file) == before['authorization_hash']
    result = dict(network_requests=0, old_rows_exactly_preserved=kept,
                  untouched_tables_exact=exact, old_files_and_authorizations_exact=old_files_kept,
                  new_authorization_exact=auth_kept, osm_rows_exact=table_hashes(osm) == before['osm'],
                  osm_file_identical=digest(osm) == before['osm_file'], checks=checks,
                  ledger_additions=additions, central_counts={table: len(rows) for table, rows in current.items()},
                  base_config_hash_unchanged=config_hash(config) == before['base_config_hash'],
                  scoped_plan_unchanged=plan == before['plan'])
    required = ('old_rows_exactly_preserved', 'untouched_tables_exact',
                'old_files_and_authorizations_exact', 'new_authorization_exact',
                'osm_rows_exact', 'osm_file_identical', 'base_config_hash_unchanged',
                'scoped_plan_unchanged')
    if not all(result[key] for key in required):
        raise ValueError('historical_integrity_failed')
    if any(count < 0 or count > 1 for count in additions.values()):
        raise ValueError('unexpected_ledger_additions')
    if persist:
        save_new(FINAL, result)
    return result


def execute() -> dict:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():
        raise ValueError('diagnostic_already_claimed_no_retry')
    before = json.loads(BASE.read_text(encoding='utf-8'))
    app, config, _, _, schema, plan, _, _ = schema_and_preflight()
    verify()
    auth_path = Path(before['authorization_file'])
    if digest(auth_path) != before['authorization_hash']:
        raise ValueError('authorization_changed')
    authorization = NoSortDiagnosticAuthorization.model_validate_json(auth_path.read_text(encoding='utf-8'))
    if plan != before['plan'] or schema.model_dump(mode='json') != before['schema']:
        raise ValueError('diagnostic_plan_changed')
    # Exclusive marker is written BEFORE the one authorized network attempt.
    save_new(GUARD, dict(authorization_id=authorization.authorization_id,
                         claimed_at=datetime.now(timezone.utc).isoformat(), maximum_requests=1,
                         maximum_records=1, sort_enabled=False, retries=0,
                         pagination=False, enterprise_persistence=False))
    engine = make_engine(app.app.database_url)
    try:
        result = execute_diagnostic(engine, config, schema, authorization,
                                    sort_enabled=False, credential=read_credential(config.credential_env))
        save_new(RESULT, result)
        return result
    finally:
        engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'execute', 'verify'])
    args = parser.parse_args()
    try:
        value = verify(persist=True) if args.stage == 'verify' else {'prepare': prepare, 'execute': execute}[args.stage]()
        print(json.dumps(value, indent=2))
    except Exception:
        # Never print raw payloads, private validator inputs, credentials or URLs.
        print(json.dumps(dict(stage=args.stage, error_code='diagnostic_preflight_or_guard_failed',
                              network_requests=None if args.stage == 'execute' and GUARD.exists() else 0)))
        raise SystemExit(2)
