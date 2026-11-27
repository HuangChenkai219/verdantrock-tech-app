"""Task 5.2.12 offline plan and a future explicitly approved local batch entry.

Reuse Task5.2.9's two-phase runner; never execute from plan/preflight/verify.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
from uuid import UUID
import xml.etree.ElementTree as ET

from verdantrock_leads.b2b_sources.acra.filtered_download import CANDIDATE_COLUMNS
from verdantrock_leads.b2b_sources.acra.network_environment import environment_snapshot, network_permission
from verdantrock_leads.b2b_sources.acra.version_binding import fixed_hash, version_result, binding_entry

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('_task5212_reused_runner', Path(__file__).with_name('task5_2_9_version_trial.py'))
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.BASE = Path('data/diagnostics/task5_2_12_baseline.json')
runner.GUARD = Path('data/diagnostics/task5_2_12_claimed.json')
runner.RESULT = Path('data/diagnostics/task5_2_12_result.json')
runner.FINAL = Path('data/diagnostics/task5_2_12_integrity.json')
runner.AUTH_PREFIX = 'acra_batch_task5_2_12_'
runner.AUTH_REFERENCE = ('New explicit company-owner approval of Task5.2.12 B primary23951, A secondary23951, '
    'C primary23959 only. Local Company, nine non-personal fields; current metadata discovery and once-only '
    'version lock. 18 total HTTP including metadata, 6 per task, 2 polls per task/6 total, '
    '2MiB per file/6MiB total, 20 rows per task/60 total. No retry, new scope or paid API. '
    'Execution only from a separately permitted outbound HTTPS environment.')
runner.PREFLIGHT_TESTS = Path('data/diagnostics/task5_2_12_tests.xml')
runner.MINIMUM_TESTS = 524
runner.REQUIRE_B_DISABLED = False  # Discovery validates B before the existing engine enables it.
runner.INITIALIZE_STORE = False   # Existing acra_batch0002 only; this entry never runs a migration.
runner.EXTRA_PROTECTED = tuple([
    *Path('data/diagnostics/task5_2_11').glob('*.json'),
    *Path('data/diagnostics/task5_2_10').glob('*.json'),
    *Path('docs/architecture').rglob('*.md'),
    Path(__file__), Path(__file__).with_name('task5_2_9_version_trial.py'),
])


def validate_new_authorization(value):
    auth = runner.validate_scope(value)
    if not auth.authorization_id.startswith(runner.AUTH_PREFIX):
        raise ValueError('new_batch_identity_required')
    try:
        UUID(auth.authorization_id[len(runner.AUTH_PREFIX):])
    except ValueError:
        raise ValueError('new_batch_identity_required') from None
    return auth


def plan() -> dict:
    """Fixed business intent only; actual versions and deterministic job IDs wait for discovery."""
    prototype = dict(kind='acra_versions_v1', authorization_id='acra_batch_task5_2_12_planning_only',
        execution_id='00000000-0000-0000-0000-000000000000', actor='Unapproved planning only',
        reference='Unapproved draft; not an execution authorization', issued_at=datetime.now(timezone.utc),
        selections=[dict(shard=s,dataset_id=d,side=side,code=code) for s,d,side,code in runner.SCOPES],
        maximum_requests=18,maximum_requests_per_task=6,maximum_polls_per_task=2,
        maximum_download_bytes=2097152,maximum_records_per_task=20,ssic_version='2025',
        rule_version='acra-batch-2026-10-13-v1',entity_type='Local Company',active_only=True)
    business = runner.validate_scope(prototype)
    return dict(task='5.2.12', authorization_granted=False, actual_requests=0,
        fixed_scope_hash=fixed_hash(business), locked_scope_hash=None,
        tasks=[dict(shard=s,dataset_id=d,side=side,code=code,entity_type='Local Company',
            source_version=None,task_id=None,current_metadata_required=True) for s,d,side,code in runner.SCOPES],
        columns=CANDIDATE_COLUMNS, limits=dict(http_requests=18,polls=6,polls_per_task=2,
            bytes_per_file=2097152,total_file_bytes=6291456,rows_per_task=20,total_rows=60),
        requests_per_task=dict(initial_metadata=1,initiate=1,poll_maximum=2,pre_download_metadata=1,csv=1),
        cost_estimate_usd='0',retry_count=0,databases_modified=False)


def preflight() -> dict:
    """Only read existing stores/config/tests; no authorization, backup, migration or HTTP."""
    app, legacy, main, osm = runner.context()
    config = runner.load_batch_config('config')
    store = runner.BatchStore(config.database)
    if [main.resolve(), osm.resolve(), store.path.resolve()] != [
            PROJECT/'data/leads.sqlite3', PROJECT/'data/osm_leads.sqlite3', PROJECT/'data/acra_tasks.sqlite3']:
        raise ValueError('database_path_scope')
    checks = {name:runner.integrity(path) for name,path in [('central',main),('osm',osm),('tasks',store.path)]}
    if any(v['integrity']!='ok' or v['foreign_key_errors'] for v in checks.values()):
        raise ValueError('preflight_integrity')
    if [checks[k]['revision'] for k in ('central','osm','tasks')] != ['0007','osm0001','acra_batch0002']:
        raise ValueError('preflight_database_revision')
    rows = runner.table_hashes(main)
    if any(len(rows[k])!=n for k,n in dict(companies=5,provider_identifiers=38,acra_candidates=3,
            review_queue=42,field_evidence=33).items()) or len(runner.table_hashes(osm)['osm_records'])!=27:
        raise ValueError('preflight_history_changed_review_required')
    if not all(getattr(legacy.rights,k)=='permitted' for k in ('commercial_internal','b2b_prospecting','crm_storage','retention')):
        raise ValueError('preflight_rights')
    datasets=[]
    for shard,identity,_,_ in runner.SCOPES:
        dataset=store.dataset(shard)
        if dataset['dataset_id']!=identity or dataset['origin']!='official_api' or dataset['synthetic'] or dataset['status'] in {'retired','not_in_latest_catalog'}:
            raise ValueError('preflight_dataset_origin')
        datasets.append(dict(shard=shard,dataset_id=identity,enabled=bool(dataset['enabled']),
            catalog_status=dataset['status'],last_known_version_not_execution_snapshot=dataset['source_version']))
    suite=ET.parse(runner.PREFLIGHT_TESTS).getroot().find('testsuite') if runner.PREFLIGHT_TESTS.exists() else None
    tests_ready=bool(suite is not None and suite.get('failures')=='0' and suite.get('errors')=='0'
                     and int(suite.get('tests'))>=runner.MINIMUM_TESTS)
    return dict(stage='offline_preflight',offline_ready=tests_ready,tests_evidence_ready=tests_ready,
        tests_count=int(suite.get('tests')) if suite is not None else None,checks=checks,datasets=datasets,
        environment=environment_snapshot(),plan=plan(),actual_requests=0,databases_modified=False)


def require_permission(*,batch_authorized=False,environment_authorized=False):
    if not batch_authorized:
        raise ValueError('batch_approval_required')
    permission=network_permission(explicitly_authorized=environment_authorized)
    if permission!='explicitly_authorized':
        raise ValueError('network_environment_prohibited' if permission=='prohibited' else 'network_environment_unconfirmed')
    snapshot=environment_snapshot()
    if (not snapshot['certifi_file_exists'] or any(v for k,v in snapshot['proxy_environment_present'].items()
            if k.casefold()!='no_proxy') or any(v['present'] for v in snapshot['ca_environment'].values())):
        raise ValueError('proxy_or_ca_policy_requires_review')


def prepare(**permission):
    require_permission(**permission)
    if not preflight()['offline_ready']:
        raise ValueError('preflight_tests_failed')
    return runner.prepare()


def execute(**permission):
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if runner.GUARD.exists() or runner.RESULT.exists():
        raise ValueError('trial_already_claimed')
    require_permission(**permission)
    value=json.loads(runner.BASE.read_text(encoding='utf-8'))
    validate_new_authorization(value['authorization'])
    return runner.execute()


def verify() -> dict:
    if not runner.BASE.exists():
        return dict(stage='offline_verify',prepared=False,actual_requests=0,databases_modified=False)
    value=json.loads(runner.BASE.read_text(encoding='utf-8'))
    auth=validate_new_authorization(value['authorization'])
    history=runner.verify(persist=False)
    config=runner.load_batch_config('config');store=runner.BatchStore(config.database)
    execution=version_result(store,auth.authorization_id) if binding_entry(store,auth.authorization_id) else None
    return dict(stage='offline_verify',prepared=True,history=history,execution=execution,
        actual_requests=execution['network_requests'] if execution else 0,databases_modified=False)


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['plan','preflight','prepare','execute','verify'])
    parser.add_argument('--batch-authorized',action='store_true',help='Only after a NEW explicit owner approval; this task is planning only.')
    parser.add_argument('--environment-authorized',action='store_true',help='Separately confirmed outbound HTTPS permission; never overrides a ban.')
    args=parser.parse_args(argv)
    try:
        if Path.cwd().resolve()!=PROJECT:
            raise ValueError('project_working_directory_required')
        output=(plan() if args.stage=='plan' else preflight() if args.stage=='preflight' else verify()
                if args.stage=='verify' else prepare(batch_authorized=args.batch_authorized,
                environment_authorized=args.environment_authorized) if args.stage=='prepare'
                else execute(batch_authorized=args.batch_authorized,environment_authorized=args.environment_authorized))
        print(json.dumps(output,ensure_ascii=False,indent=2))
        if args.stage=='preflight' and (not output['offline_ready'] or output['environment']['network_permission']=='prohibited'):
            return 2
        return 2 if args.stage=='execute' and output['phase']!='completed' else 0
    except (ValueError,OSError):
        import sys
        error=sys.exc_info()[1]
        allowed={'batch_approval_required','network_environment_prohibited','network_environment_unconfirmed',
            'proxy_or_ca_policy_requires_review','trial_already_claimed','project_working_directory_required'}
        code=str(error) if str(error) in allowed else 'batch_preflight_or_integrity_failed'
        print(json.dumps(dict(status='stopped',error_code=code,actual_requests=None)))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
