"""Task5.2.1: new authorization, one request, aggregate-only evidence, no retries."""
from collections import Counter
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
from uuid import uuid4

from task5_acceptance import digest, table_hashes
from task5_2_live_acceptance import context, integrity, save_new
from task5_2_1_offline_audit import readonly_backup
from verdantrock_leads.b2b_sources.acra.cli import preflight
from verdantrock_leads.b2b_sources.acra.diagnostic import DiagnosticAuthorization, diagnostic_plan, execute_diagnostic
from verdantrock_leads.b2b_sources.acra.models import DatasetSchema
from verdantrock_leads.environment import read_credential
from verdantrock_leads.storage import make_engine

ROOT = Path('data/diagnostics')
BASE = ROOT / 'task5_2_1_live_baseline.json'
GUARD = ROOT / 'task5_2_1_live_claimed.json'
RESULT = ROOT / 'task5_2_1_live_result.json'
FINAL = ROOT / 'task5_2_1_live_integrity.json'
REPORT = Path('TASK5_2_1_DIAGNOSTIC_REPORT.md')


def protected_files() -> dict:
    files = [*Path('config').glob('*.yaml'), *Path('data/authorizations').glob('*.json'),
             *ROOT.glob('*.json'), *Path('.').glob('TASK*_REPORT.md')]
    return {str(p): digest(p) for p in files if p not in {BASE, GUARD, RESULT, FINAL, REPORT}}


def schema_and_preflight():
    app, config, main, osm = context()
    prior = json.loads((ROOT / 'task5_2_live_result.json').read_text(encoding='utf-8'))
    evidence = prior['acceptance_audit']['metadata']
    schema = DatasetSchema(dataset_id=evidence['dataset_id'], name=evidence['name'],
        release_at=evidence['source_release'], columns=evidence['resolved_field_ids'])
    plan = diagnostic_plan(config, schema)
    preview = json.loads((ROOT / 'task5_2_1_request_audit.json').read_text(encoding='utf-8'))
    if plan['config_hash'] != preview['config_hash'] or plan['parameters'] != preview['proposed_one_request']['parameters']:
        raise ValueError('historical_request_scope_changed')
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    check = preflight(config, main)
    if not check['offline_ready'] or any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values()):
        raise ValueError('offline_preflight_failed')
    return app, config, main, osm, schema, plan, checks, check


def prepare() -> dict:
    if BASE.exists() or GUARD.exists() or RESULT.exists():
        raise ValueError('diagnostic_evidence_already_exists')
    app, config, main, osm, schema, plan, checks, check = schema_and_preflight()
    identity = uuid4().hex
    authorization = DiagnosticAuthorization(authorization_id='acra_task5_2_1_' + identity,
        actor='Current human user', reference='Explicit current Task5.2.1 authorization: one C/primary 23951 datastore request; limit=1 offset=0; unchanged fields/filters/sort; no enterprise persistence; no retries or pagination',
        issued_at=datetime.now(timezone.utc), config_hash=plan['config_hash'], request_hash=plan['request_hash'])
    auth_path = Path('data/authorizations') / (authorization.authorization_id + '.json')
    snapshot = dict(prepared_at=datetime.now(timezone.utc).isoformat(), network_requests=0,
        authorization_file=str(auth_path), schema=schema.model_dump(mode='json'), plan=plan,
        central=table_hashes(main), osm=table_hashes(osm), osm_file=digest(osm),
        protected_files=protected_files(), report_bytes=REPORT.stat().st_size, report_hash=digest(REPORT),
        checks=checks, preflight=check,
        backups=[readonly_backup(main, identity), readonly_backup(osm, identity)])
    save_new(BASE, snapshot); save_new(auth_path, authorization.model_dump(mode='json'))
    return dict(stage='prepared', network_requests=0, authorization_file=str(auth_path), checks=checks,
                optional_credential_present=check['optional_credential_present'],
                maximum_requests=1, maximum_records=1, plan=plan, backups=snapshot['backups'])


def verify(*, persist=False) -> dict:
    from hashlib import sha256
    before = json.loads(BASE.read_text(encoding='utf-8'))
    _, config, main, osm, _, plan, checks, _ = schema_and_preflight()
    current = table_hashes(main); previous = before['central']
    kept = all(not (Counter(rows) - Counter(current.get(t, []))) for t, rows in previous.items())
    exact = all(rows == current.get(t) for t, rows in previous.items() if t not in {'acra_runs', 'acra_calls'})
    additions = {t: len(current[t]) - len(previous[t]) for t in ('acra_runs', 'acra_calls')}
    protected = all(Path(p).is_file() and digest(p) == value for p, value in before['protected_files'].items())
    report_kept = sha256(REPORT.read_bytes()[:before['report_bytes']]).hexdigest() == before['report_hash']
    result = dict(network_requests=0, old_rows_exactly_preserved=kept, untouched_tables_exact=exact,
        old_files_and_authorizations_exact=protected, prior_report_preserved=report_kept,
        osm_rows_exact=table_hashes(osm) == before['osm'], osm_file_identical=digest(osm) == before['osm_file'],
        checks=checks, ledger_additions=additions,
        central_counts={t: len(r) for t, r in current.items()}, config_hash_unchanged=plan['config_hash'] == before['plan']['config_hash'])
    if not all(result[k] for k in ('old_rows_exactly_preserved', 'untouched_tables_exact',
        'old_files_and_authorizations_exact', 'prior_report_preserved', 'osm_rows_exact', 'osm_file_identical', 'config_hash_unchanged')):
        raise ValueError('historical_integrity_failed')
    if any(count < 0 or count > 1 for count in additions.values()):
        raise ValueError('unexpected_ledger_additions')
    if persist: save_new(FINAL, result)
    return result


def execute() -> dict:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():
        raise ValueError('diagnostic_already_claimed_no_retry')
    before = json.loads(BASE.read_text(encoding='utf-8'))
    app, config, main, osm, schema, plan, checks, check = schema_and_preflight()
    verify()
    authorization = DiagnosticAuthorization.model_validate_json(Path(before['authorization_file']).read_text(encoding='utf-8'))
    if plan != before['plan'] or schema.model_dump(mode='json') != before['schema']:
        raise ValueError('diagnostic_plan_changed')
    # Atomic exclusive marker is retained even if HTTP or subsequent storage fails.
    save_new(GUARD, dict(authorization_id=authorization.authorization_id,
        claimed_at=datetime.now(timezone.utc).isoformat(), maximum_requests=1, maximum_records=1,
        retries=0, pagination=False, enterprise_persistence=False))
    engine = make_engine(app.app.database_url)
    try:
        result = execute_diagnostic(engine, config, schema, authorization, credential=read_credential(config.credential_env))
        save_new(RESULT, result)
        return result
    finally:
        engine.dispose()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'execute', 'verify'])
    args = parser.parse_args()
    try:
        output = verify(persist=True) if args.stage == 'verify' else {'prepare': prepare, 'execute': execute}[args.stage]()
        print(json.dumps(output, indent=2))
    except Exception:
        # No exception contents: validator values and raw files must stay private.
        print(json.dumps(dict(stage=args.stage, error_code='diagnostic_preflight_or_guard_failed',
                              network_requests=None if args.stage == 'execute' and GUARD.exists() else 0)))
        raise SystemExit(2)
