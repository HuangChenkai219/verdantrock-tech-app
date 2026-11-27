"""Explicit Task 5.2.4 grant: offline prepare, at most eight HTTP attempts, verify.

Each invocation claims a durable marker before networking. No credentials,
download URLs, raw CSV, error body or individual enterprise fields are printed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from task5_acceptance import digest, table_hashes
from task5_2_live_acceptance import context, integrity, save_new
from verdantrock_leads.b2b_sources.acra.adapter import rights_for
from verdantrock_leads.b2b_sources.acra.cli import preflight
from verdantrock_leads.b2b_sources.acra.db import ACRARun, ACRACall, ACRACandidate, ACRAObservation
from verdantrock_leads.b2b_sources.acra.filtered_transport import (
    API_BASE, DATASET_ID, FilteredDownloadClient, FilteredDownloadError,
    download_body, parse_projected_csv, audit_metadata,
)
from verdantrock_leads.b2b_sources.acra.service import ACRAService, config_hash
from verdantrock_leads.storage import make_engine

DIAG = Path('data/diagnostics')
BASE = DIAG / 'task5_2_4_baseline.json'
GUARD = DIAG / 'task5_2_4_claimed.json'
RESULT = DIAG / 'task5_2_4_result.json'
FINAL = DIAG / 'task5_2_4_integrity.json'
MODE = 'full_filtered_trial'


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def plan() -> dict:
    return dict(mode=MODE, dataset_id=DATASET_ID, method='GET', body=download_body(),
                initiate_url=API_BASE + '/initiate-download', poll_url=API_BASE + '/poll-download',
                maximum_requests=8, maximum_polls=3, maximum_downloads=1,
                maximum_bytes=2097152, maximum_sample_rows=20, min_interval_seconds=12.1,
                retries=0, follow_redirects=False, full_download=False,
                datastore_fallback=False, paid_apis=False, estimated_cost_usd='0')


def protected_files() -> dict:
    paths = [*Path('config').glob('*.yaml'), *Path('data/authorizations').glob('*.json'),
             *DIAG.glob('*.json'), *Path('.').glob('TASK*_REPORT.md')]
    excluded = {BASE, GUARD, RESULT, FINAL, Path('TASK5_2_4_ACCEPTANCE_REPORT.md'),
                Path('TASK5_2_4_DATA_QUALITY_REPORT.md')}
    return {str(p): digest(p) for p in paths if p not in excluded}


def backup(path: Path, identity: str) -> str:
    target = path.parent / 'backups' / f'task5_2_4_before_{identity}_{path.name}'
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb'):
        pass
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as source:
        with sqlite3.connect(target) as dest:
            source.backup(dest)
            if dest.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('backup_integrity_failed')
    return str(target)


def prepare() -> dict:
    if BASE.exists() or GUARD.exists():
        raise ValueError('historical_trial_already_prepared')
    app, config, main, osm = context()
    checked = preflight(config, main)
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    if (not checked['offline_ready'] or checks['central']['revision'] != '0007'
            or checks['osm']['revision'] != 'osm0001'
            or any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values())):
        raise ValueError('offline_preflight_failed')
    old = table_hashes(main)
    required = {'companies': 5, 'review_queue': 39, 'provider_identifiers': 38,
                'field_evidence': 33, 'acra_runs': 3, 'acra_calls': 4}
    # Actual table names are verified against this project's existing schema.
    for table, count in required.items():
        if table not in old or (len(old[table]) < count if table in {'acra_runs','acra_calls'} else len(old[table]) != count):
            raise ValueError('historical_count_changed')
    identity = str(uuid4())
    authorization_id = 'task5_2_4_' + str(uuid4())
    task_plan = plan()
    plan_hash = sha256(json.dumps(task_plan, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    authorization = dict(authorization_id=authorization_id, actor='user', issued_at=now(),
        reference='Task5.2.4 explicit user grant: <=8 HTTP attempts, <=3 polls, C only; '
                  'projected Primary SSIC 23951 AND Local Company; <=2 MiB; first20 sample; stage and dedupe.',
        request_hash=plan_hash, maximum_requests=8, maximum_records=20)
    auth_path = Path('data/authorizations') / (authorization_id + '.json')
    baseline = dict(identity=identity, prepared_at=now(), plan=task_plan, request_hash=plan_hash,
        authorization_file=str(auth_path), authorization=authorization, legacy_config_hash=config_hash(config),
        central=old, osm=table_hashes(osm), osm_file=digest(osm), protected_files=protected_files(),
        checks=checks, backups=[backup(main, identity), backup(osm, identity)])
    save_new(auth_path, authorization)
    save_new(BASE, baseline)
    return dict(stage='prepared', identity=identity, authorization_id=authorization_id,
                request_hash=plan_hash, checks=checks, historical_counts={k:len(v) for k,v in old.items()},
                maximum_requests=8, network_requests=0, backups=baseline['backups'])


def verify(*, persist=False) -> dict:
    app, config, main, osm = context()
    before = json.loads(BASE.read_text(encoding='utf-8'))
    current = table_hashes(main)
    mutable = {'acra_runs', 'acra_calls', 'acra_candidates', 'acra_observations', 'review_queue'}
    kept = all(all(row in current.get(table, []) for row in rows)
               for table, rows in before['central'].items())
    unchanged = all(current.get(t) == rows for t, rows in before['central'].items() if t not in mutable)
    protected = all(Path(p).is_file() and digest(p) == h for p,h in before['protected_files'].items())
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    result = dict(old_rows_exactly_preserved=kept, unrelated_tables_exact=unchanged,
        historical_files_exact=protected, osm_rows_exact=table_hashes(osm) == before['osm'],
        osm_file_identical=digest(osm) == before['osm_file'], legacy_config_unchanged=config_hash(config) == before['legacy_config_hash'],
        checks=checks, central_counts={k:len(v) for k,v in current.items()},
        additions={k:len(current[k])-len(before['central'][k]) for k in mutable},
        authorization_exact=json.loads(Path(before['authorization_file']).read_text(encoding='utf-8')) == before['authorization'])
    keys = ['old_rows_exactly_preserved','unrelated_tables_exact','historical_files_exact',
            'osm_rows_exact','osm_file_identical','legacy_config_unchanged','authorization_exact']
    if (not all(result[k] for k in keys)
            or any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values())):
        raise ValueError('historical_integrity_failed')
    if persist:
        save_new(FINAL, result)
    return result


def execute() -> dict:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():
        raise ValueError('authorization_already_claimed')
    verify()
    before = json.loads(BASE.read_text(encoding='utf-8'))
    if before['plan'] != plan():
        raise ValueError('request_plan_changed')
    app, config, main, osm = context()
    run_id = str(uuid4())
    engine = make_engine(app.app.database_url)
    # Durable claim before the run and before any real HTTP attempt.
    save_new(GUARD, dict(run_id=run_id, authorization_id=before['authorization']['authorization_id'], claimed_at=now()))
    with Session(engine) as session, session.begin():
        session.add(ACRARun(id=run_id, authorization_id=before['authorization']['authorization_id'],
            authorization_json=json.dumps(before['authorization']), plan_json=json.dumps(plan()),
            status='running', started_at=now()))
    call_metrics = []

    def reserve(operation, parameters):
        if operation not in {'metadata','initiate_download','poll_download','download_file'}:
            raise FilteredDownloadError('dataset_scope')
        if operation in {'initiate_download','poll_download'} and parameters != download_body():
            raise FilteredDownloadError('request_scope')
        with Session(engine) as session, session.begin():
            calls = list(session.scalars(select(ACRACall).where(ACRACall.run_id == run_id)))
            grant_calls = list(session.scalars(select(ACRACall).join(ACRARun)
                .where(ACRARun.authorization_id.startswith('task5_2_4_'))))
            if len(grant_calls) >= 8:
                raise FilteredDownloadError('grant_request_limit')
            if operation == 'poll_download' and sum(c.operation == operation for c in grant_calls) >= 3:
                raise FilteredDownloadError('grant_poll_limit')
            if len(calls) >= 8:
                raise FilteredDownloadError('request_limit')
            if sum(c.operation == operation for c in calls) >= {'metadata':1,'initiate_download':1,'poll_download':3,'download_file':1}[operation]:
                raise FilteredDownloadError('operation_limit')
            ticket = str(uuid4())
            session.add(ACRACall(id=ticket, run_id=run_id, sequence=len(calls)+1,
                operation=operation, dataset_id=DATASET_ID, parameters_json=json.dumps(parameters),
                status='reserved', started_at=now()))
        return ticket

    def finish(ticket, **values):
        with Session(engine) as session, session.begin():
            call = session.get(ACRACall, ticket)
            call.status = values['status']
            call.http_status = values['http_status']
            call.response_bytes = values['response_bytes']
            call.ended_at = now()
            call_metrics.append(dict(call_id=ticket, sequence=call.sequence, operation=call.operation, **values))

    result = dict(run_id=run_id, authorization_id=before['authorization']['authorization_id'],
                  status='running', error_code=None, network_requests=0, cost_estimate_usd='0',
                  records_received=0, legal_candidates=0, staged=0, replay_duplicates=0,
                  production_confirmed=0, sales_approved=0, no_raw_content_persisted=True)
    client = FilteredDownloadClient(reserve=reserve, finish=finish)
    try:
        if MODE == 'poll_continuation':
            prior = json.loads((DIAG / 'task5_2_4_slot2_result.json').read_text(encoding='utf-8'))
            if prior['error_code'] != 'download_origin' or prior['network_requests'] != 3:
                raise FilteredDownloadError('continuation_evidence_invalid')
            result['metadata_columns'] = prior['metadata_columns']
            result['source_release_at'] = prior['source_release_at']
            release_at = datetime.fromisoformat(prior['source_release_at'])
        else:
            metadata = client.metadata()
            schema, selected_metadata = audit_metadata(metadata)
            result['metadata_columns'] = selected_metadata
            result['source_release_at'] = schema.release_at.isoformat() if schema.release_at else None
            release_at = schema.release_at
            client.initiate()
        url = None
        for _ in range(3):
            url = client.poll()
            if url:
                break
        if not url:
            raise FilteredDownloadError('not_ready_poll_limit')
        content = client.download(url)
        records, stats = parse_projected_csv(content, config, observed_at=datetime.now(timezone.utc),
            source_release_at=release_at, synthetic=False)
        result.update(records_received=stats['sample_rows'], legal_candidates=len(records), csv_validation=stats,
                      download_complete=client.file_complete)
        # Backups already exist. One transaction stages every legal DTO, no promotion.
        with Session(engine) as session, session.begin():
            service = ACRAService(session, config, osm_database=osm)
            grant = rights_for(config, DATASET_ID)
            for record in records:
                item = service.stage(record, grant, run_id=run_id)
                result['staged'] += int(not item['duplicate'])
        with Session(engine) as session, session.begin():
            service = ACRAService(session, config, osm_database=osm)
            grant = rights_for(config, DATASET_ID)
            for record in records:
                item = service.stage(record, grant, run_id=run_id)
                result['replay_duplicates'] += int(item['duplicate'])
            result['different_uen'] = len({r.registration_number for r in records})
            result['candidate_count'] = session.scalar(select(func.count()).select_from(ACRACandidate))
            result['observation_count'] = session.scalar(select(func.count()).select_from(ACRAObservation))
        result['status'] = 'completed' if records else 'valid_empty_or_excluded'
    except FilteredDownloadError as error:
        result.update(status='failed', error_code=error.code, diagnostic=error.diagnostic)
    except Exception:
        # Transaction rollback protects partial staging; never stringify exception.
        result.update(status='failed', error_code='local_processing_error')
    finally:
        result.update(network_requests=client.requests, polls=client.polls, download_bytes=client.download_bytes,
                      calls=call_metrics, ended_at=now(), file_origin_kind=client.file_origin_kind)
        with Session(engine) as session, session.begin():
            run = session.get(ACRARun, run_id)
            run.status = result['status']
            run.error_code = result['error_code']
            run.ended_at = result['ended_at']
            run.statistics_json = json.dumps(result)
        save_new(RESULT, result)
        engine.dispose()
    result['integrity'] = verify()
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare','execute','verify'])
    parser.add_argument('--slot', type=int, choices=[1,2,3,4], default=1,
                        help='Slot2 preserves the locally aborted slot1; grant-wide HTTP limits still apply.')
    args = parser.parse_args()
    stage = args.stage
    if args.slot in {2,3,4}:
        BASE = DIAG / f'task5_2_4_slot{args.slot}_baseline.json'
        GUARD = DIAG / f'task5_2_4_slot{args.slot}_claimed.json'
        RESULT = DIAG / f'task5_2_4_slot{args.slot}_result.json'
        FINAL = DIAG / f'task5_2_4_slot{args.slot}_integrity.json'
    if args.slot in {3,4}:
        MODE = 'poll_continuation'
    try:
        outcome = verify(persist=True) if stage == 'verify' else {'prepare':prepare,'execute':execute}[stage]()
        print(json.dumps(outcome, ensure_ascii=False, indent=2))
    except Exception:
        print(json.dumps({'status':'stopped','error_code':'local_precondition_or_integrity_failed'}))
        raise SystemExit(1)
