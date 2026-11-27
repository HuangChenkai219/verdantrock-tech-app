"""The explicitly authorized three-task trial; no generic discovery or retry.

Prepare and verify are offline. Execute durably consumes a single-use marker.
CSV and signed URLs stay in memory; real replay uses the same observations.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4
import xml.etree.ElementTree as ET

from task5_acceptance import table_hashes, digest
from task5_2_live_acceptance import context, integrity, save_new
from verdantrock_leads.storage import make_engine
from verdantrock_leads.b2b_sources.acra import batch_executor
from verdantrock_leads.b2b_sources.acra.batch import BatchStore, load_batch_config, hash_task_scope
from verdantrock_leads.b2b_sources.acra.batch_cli import backup
from verdantrock_leads.b2b_sources.acra.batch_planning import plan_selected
from verdantrock_leads.b2b_sources.acra.batch_quality import task_quality
from verdantrock_leads.b2b_sources.acra.filtered_transport import download_body, FilteredDownloadClient

ROOT = Path('data/diagnostics')
BASE = ROOT / 'task5_2_8_baseline.json'
GUARD = ROOT / 'task5_2_8_claimed.json'
RESULT = ROOT / 'task5_2_8_result.json'
FINAL = ROOT / 'task5_2_8_integrity.json'
SCOPES = (
    ('B', 'd_3a3807c023c61ddfba947dc069eb53f2', 'primary', '23951'),
    ('A', 'd_8575e84912df3c28995b8e6e0e05205a', 'secondary', '23951'),
    ('C', 'd_c0650f23e94c42e7a20921f4c5b75c24', 'primary', '23959'),
)


def validate_plan(plan: dict) -> None:
    """Reject any expansion, extra column, changed filter or resource cap."""
    if len(plan['tasks']) != 3 or plan['maximum_requests'] != 18 or not plan['within_budget']:
        raise ValueError('trial_scope')
    for task, expected in zip(plan['tasks'], SCOPES, strict=True):
        if ((task['shard'], task['dataset_id'], task['side'], task['code']) != expected
            or task['entity_type'] != 'Local Company' or not task['active_only']
            or task['ssic_version'] != '2025' or task['max_download_bytes'] != 2097152
            or task['max_records'] != 20 or task['maximum_polls'] != 2
            or task['body'] != download_body(side=task['side'], code=task['code'])
            or task['status'] == 'skip_unchanged'):
            raise ValueError('trial_scope')
    if plan['scope_hash'] != hash_task_scope(plan['tasks'], include_discovery=False):
        raise ValueError('trial_scope')


def prepare() -> dict:
    if BASE.exists() or GUARD.exists() or RESULT.exists():
        raise ValueError('trial_already_prepared')
    app, legacy, main, osm = context()
    config = load_batch_config('config'); store = BatchStore(config.database)
    if not all(getattr(legacy.rights, k) == 'permitted'
               for k in ('commercial_internal', 'b2b_prospecting', 'crm_storage', 'retention')):
        raise ValueError('preflight_rights')
    suite = ET.parse(ROOT / 'task5_2_8_preflight_tests.xml').getroot().find('testsuite')
    if suite is None or suite.get('failures') != '0' or suite.get('errors') != '0':
        raise ValueError('preflight_tests_failed')
    checks = {k: integrity(p) for k, p in [('central', main), ('osm', osm), ('tasks', store.path)]}
    if (any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values())
        or [checks[k]['revision'] for k in ('central', 'osm', 'tasks')]
            != ['0007', 'osm0001', 'acra_batch0001']):
        raise ValueError('preflight_integrity')
    rows = table_hashes(main)
    required = dict(companies=5, provider_identifiers=38, field_evidence=33, review_queue=42, acra_candidates=3)
    if any(len(rows[k]) != n for k, n in required.items()) or len(table_hashes(osm)['osm_records']) != 27:
        raise ValueError('preflight_history')
    for shard, identity, _, _ in SCOPES:
        dataset = store.dataset(shard)
        if dataset['dataset_id'] != identity or dataset['origin'] != 'official_api' or dataset['synthetic']:
            raise ValueError('preflight_catalog_origin')
        if shard == 'B' and (dataset['enabled'] or dataset['schema_json']):
            raise ValueError('preflight_b_admission_state')
        if shard != 'B' and not dataset['enabled']:
            raise ValueError('preflight_dataset_disabled')
        client = FilteredDownloadClient(reserve=lambda *_: None, finish=lambda *_: None, dataset_id=identity)
        if client.base != f'https://api-open.data.gov.sg/v1/public/api/datasets/{identity}':
            raise ValueError('preflight_endpoint')
        client.session.close()
    selections = [f'{shard}:{side}:{code}' for shard, _, side, code in SCOPES]
    plan = plan_selected(store, config, selections=selections, max_tasks=3,
                         request_budget=18, include_discovery=False)
    validate_plan(plan)
    previous = json.loads((ROOT / 'task5_2_7_dry_run.json').read_text(encoding='utf-8'))
    if plan['scope_hash'] != previous['scope_hash']:
        raise ValueError('preflight_scope_changed')
    if any(any(j['id'] == t['id'] for j in store.jobs()) for t in plan['tasks']):
        raise ValueError('preflight_task_already_claimed')
    execution_id = str(uuid4()); authorization_id = 'acra_batch_task5_2_8_' + str(uuid4())
    grant = dict(kind='acra_batch_v1', authorization_id=authorization_id, actor='Current human user',
        reference='Explicit Task5.2.8 authorization: B primary23951, A secondary23951, C primary23959; '
                  'Local Company, nine non-personal columns; 18 total HTTP, 6 per task, 2 polls per task/6 total, '
                  '2MiB per file/6MiB total, 20 processed rows per task/60 total. '
                  'B disabled metadata admission only, enable after verified own schema/version and rights. '
                  'No retry, discovery refresh, other scopes/APIs or paid services. RAM-only local replay permitted.',
        issued_at=datetime.now(timezone.utc).isoformat(), scope_hash=plan['scope_hash'],
        task_ids=[t['id'] for t in plan['tasks']], maximum_requests=18, maximum_polls_per_task=2,
        mode='execute', include_discovery=False)
    authorization_file = Path('data/authorizations') / (authorization_id + '.json')
    protected = {str(p): digest(p) for p in [*Path('config').glob('*.yaml'),
        *Path('data/authorizations').glob('*.json'), *ROOT.glob('*.json'), *Path('.').glob('TASK*.md')]}
    baseline = dict(execution_id=execution_id, prepared_at=datetime.now(timezone.utc).isoformat(),
        plan=plan, authorization=grant, authorization_file=str(authorization_file),
        schema_preflight_task_ids=[plan['tasks'][0]['id']], maximum_requests_per_task=6,
        checks=checks, central=rows, osm=table_hashes(osm), osm_file=digest(osm),
        tasks=table_hashes(store.path), dataset_ids=[d['dataset_id'] for d in store.datasets()],
        protected_files=protected, backups=[backup(main), backup(osm), backup(store.path)],
        preflight_tests=int(suite.get('tests')))
    save_new(BASE, baseline); save_new(authorization_file, grant)
    store.save_tasks(plan)
    return dict(stage='prepared', execution_id=execution_id, authorization_id=authorization_id,
                scope_hash=plan['scope_hash'], checks=checks, backups=baseline['backups'], network_requests=0)


def verify(*, persist=False) -> dict:
    _, _, main, osm = context(); store = BatchStore(load_batch_config('config').database)
    baseline = json.loads(BASE.read_text(encoding='utf-8'))
    current = table_hashes(main); tasks = table_hashes(store.path)
    checks = {k: integrity(p) for k, p in [('central', main), ('osm', osm), ('tasks', store.path)]}
    mutable = {'acra_candidates', 'acra_observations', 'acra_actions', 'review_queue'}
    result = dict(old_central_rows_preserved=all(all(r in current.get(k, []) for r in rows)
            for k, rows in baseline['central'].items()),
        unrelated_tables_exact=all(current[k] == rows for k, rows in baseline['central'].items() if k not in mutable),
        old_task_history_preserved=all(all(r in tasks.get(k, []) for r in rows)
            for k, rows in baseline['tasks'].items() if k not in {'datasets', 'record_states'}),
        old_record_observations_preserved=all(all(r in tasks.get(k, []) for r in rows)
            for k, rows in baseline['tasks'].items() if k == 'changes'),
        old_dataset_ids_preserved=set(baseline['dataset_ids']) <= {d['dataset_id'] for d in store.datasets()},
        osm_rows_exact=table_hashes(osm) == baseline['osm'], osm_file_exact=digest(osm) == baseline['osm_file'],
        protected_files_exact=all(Path(p).is_file() and digest(p) == h for p, h in baseline['protected_files'].items()),
        authorization_exact=json.loads(Path(baseline['authorization_file']).read_text()) == baseline['authorization'],
        checks=checks, central_counts={k: len(v) for k, v in current.items()},
        task_counts={k: len(v) for k, v in tasks.items()},
        central_additions={k: len(v)-len(baseline['central'].get(k, [])) for k, v in current.items()},
        task_additions={k: len(v)-len(baseline['tasks'].get(k, [])) for k, v in tasks.items()})
    if (not all(v for k, v in result.items() if k.endswith('_preserved') or k.endswith('_exact'))
        or any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values())):
        raise ValueError('historical_integrity_failed')
    if persist:
        save_new(FINAL, result)
    return result


def replay_hook(original, audit):
    def ingest(store, engine, legacy, config, task, content, **kwargs):
        first = original(store, engine, legacy, config, task, content, **kwargs)
        before_main = table_hashes(Path(engine.url.database)); before_tasks = table_hashes(store.path)
        repeated = original(store, engine, legacy, config, task, content, **kwargs)
        replay = dict(new_candidates=repeated['new_candidates'], new_reviews=repeated['new_reviews'],
            same_source_duplicates=repeated['same_source_duplicates'],
            central_rows_exact=before_main == table_hashes(Path(engine.url.database)),
            task_rows_exact=before_tasks == table_hashes(store.path), extra_http_requests=0)
        audit[task['id']] = replay
        if replay['new_candidates'] or replay['new_reviews'] or not replay['central_rows_exact'] or not replay['task_rows_exact']:
            raise ValueError('replay_not_idempotent')
        return first
    return ingest


def execute() -> dict:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():
        raise ValueError('trial_already_claimed')
    verify(); baseline = json.loads(BASE.read_text(encoding='utf-8')); validate_plan(baseline['plan'])
    app, legacy, _, _ = context(); config = load_batch_config('config'); store = BatchStore(config.database)
    if any(store.job(t['id'])['status'] != 'planned' for t in baseline['plan']['tasks']):
        raise ValueError('trial_job_state')
    if baseline['schema_preflight_task_ids'] != [baseline['plan']['tasks'][0]['id']] or baseline['maximum_requests_per_task'] != 6:
        raise ValueError('trial_admission_scope')
    save_new(GUARD, dict(execution_id=baseline['execution_id'], authorization_id=baseline['authorization']['authorization_id'],
                        claimed_at=datetime.now(timezone.utc).isoformat()))
    engine = make_engine(app.app.database_url); replay = {}; original = batch_executor.ingest_csv
    batch_executor.ingest_csv = replay_hook(original, replay)
    result = dict(execution_id=baseline['execution_id'], started_at=datetime.now(timezone.utc).isoformat(), synthetic=False)
    try:
        result.update(batch_executor.execute_batch(store, engine, legacy, config, baseline['authorization'],
            schema_preflight_task_ids=tuple(baseline['schema_preflight_task_ids']), maximum_requests_per_task=6))
    except KeyboardInterrupt:
        result.update(status='cancelled', error_code='cancelled')
    except Exception:
        result.update(status='failed', error_code='local_validation_or_processing_error')
    finally:
        batch_executor.ingest_csv = original; engine.dispose()
    calls = [c for c in store.calls() if c['grant_id'] == baseline['authorization']['authorization_id']]
    qualities = [task_quality(store, t['id']) for t in baseline['plan']['tasks']]
    result.update(authorization_id=baseline['authorization']['authorization_id'], scope_hash=baseline['plan']['scope_hash'],
        calls=calls, qualities=qualities, reserved_requests=len(calls),
        network_requests=sum(c['status'] != 'reserved' for c in calls),
        poll_count=sum(c['operation'] == 'poll_download' for c in calls),
        file_bytes=sum(c['response_bytes'] for c in calls if c['operation'] == 'download_file'),
        replay=replay, cost_estimate_usd='0', ended_at=datetime.now(timezone.utc).isoformat(),
        no_raw_csv_or_signed_url_persisted=True)
    save_new(RESULT, result)
    verification = verify(persist=True)
    return dict(execution_id=result['execution_id'], authorization_id=result['authorization_id'],
                network_requests=result['network_requests'], poll_count=result['poll_count'],
                file_bytes=result['file_bytes'], qualities=qualities, replay=replay, verification=verification)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('stage', choices=['prepare', 'execute', 'verify'])
    args = parser.parse_args()
    try:
        value = prepare() if args.stage == 'prepare' else execute() if args.stage == 'execute' else verify()
        print(json.dumps(value, ensure_ascii=False, indent=2))
    except (ValueError, OSError):
        print(json.dumps({'status': 'stopped', 'error_code': 'trial_preflight_or_integrity_failed'}))
        raise SystemExit(2)
