"""Offline Task 5.1 evidence: no requests or formal data mutations."""
import hashlib
import json
from pathlib import Path
import sqlite3
from datetime import datetime,timezone
from uuid import uuid4
from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.service import database_path
from verdantrock_leads.multi_source.offline_cli import handle
from verdantrock_leads.b2b_sources.quality import quality_report
from verdantrock_leads.b2b_sources.catalog import load_catalog,score
from verdantrock_leads.search_planning.planner import usage_snapshot
from verdantrock_leads.search_planning.rules import readonly
from task5_acceptance import table_hashes,digest
from types import SimpleNamespace


def save_new(path,value):
    with Path(path).open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,indent=2)


def verify():
    config=load_config('config');providers=load_provider_config('config')
    baseline=json.loads(Path('data/diagnostics/task5_1_baseline.json').read_text(encoding='utf-8'))
    paths={'central':database_path(config),'osm':Path(providers.providers['osm'].options['database'])}
    now={kind:table_hashes(path) for kind,path in paths.items()};checks={}
    for kind,path in paths.items():
        with readonly(path) as con:
            checks[kind]=dict(integrity=con.execute('PRAGMA integrity_check').fetchone()[0],
                foreign_key_errors=len(con.execute('PRAGMA foreign_key_check').fetchall()),
                revision=con.execute('SELECT version_num FROM alembic_version').fetchone()[0])
    usage=usage_snapshot(paths['central'])
    result=dict(checked_at=datetime.now(timezone.utc).isoformat(),databases=checks,
        all_historical_rows_exactly_unchanged=all(now[kind]==baseline[kind] for kind in paths),
        database_files_identical=all(digest(path)==baseline['database_hashes'][str(path)] for path in paths.values()),
        historical_markers_unchanged=all(Path(path).exists() and digest(path)==hash for path,hash in baseline['markers'].items()),
        google_limits_unchanged=providers.limits['google_places'].model_dump(mode='json')==baseline['google_limits'],
        complete_usage_and_claims_unchanged=usage==baseline['usage'],
        backed_up_databases=baseline['backups'],new_provider_requests=0,
        old_and_current_counts={kind:{table:len(rows) for table,rows in tables.items()} for kind,tables in now.items()})
    if not all(result[x] for x in ['all_historical_rows_exactly_unchanged','database_files_identical','historical_markers_unchanged','google_limits_unchanged','complete_usage_and_claims_unchanged']):
        raise ValueError('Task5.1 preservation check failed')
    with readonly(paths['central']) as con:
        con.row_factory=sqlite3.Row
        failure=con.execute("SELECT * FROM planning_executions WHERE task_id=?",('97c6271e-3330-525d-b9d6-debd00e75216',)).fetchone()
        provider=con.execute('SELECT parameters_json FROM provider_runs WHERE id=?',(failure['provider_run_id'],)).fetchone()
    failure=dict(failure);configuration=json.loads(failure['configuration_json'])
    result['historical_sg_failure']=dict(task_id=failure['task_id'],status=failure['status'],
        started_at=failure['started_at'],ended_at=failure['ended_at'],error_code=failure['error_code'],
        geographic_scope=configuration['geographic_scope'],request_parameters=json.loads(provider[0]),
        retries_executed=0,root_cause='unknown_beyond_gateway_timeout')
    result['current_usage']=usage
    return result


def cli_previews(config,providers):
    commands=[dict(source_command='health'),dict(source_command='modes'),dict(source_command='vendors'),
        dict(source_command='rights',vendor='sg_acra'),dict(source_command='budget-preview',vendor='kompass',requests=1),
        dict(source_command='recovery',task_id='97c6271e-3330-525d-b9d6-debd00e75216',mode='local'),
        dict(source_command='dry-run',country='SG',region='Singapore',mode='online'),
        dict(source_command='dry-run',country='MY',region='Kuala Lumpur',mode='local')]
    return [dict(command=x['source_command'],result=handle(SimpleNamespace(config_dir='config',**x),config,providers)) for x in commands]


def offline_pbf_probe(identity):
    """Actual native parser run against explicitly synthetic PBF, not real leads."""
    import runpy
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    test=runpy.run_path('tests/test_task5_1_local_osm.py')
    directory=Path('data/test_fixtures')/f'task5_1_{identity}';directory.mkdir(parents=True,exist_ok=False)
    path,manifest=test['fixture'](directory)
    save_new(directory/'manifest.json',manifest)
    source=LocalOSMSource(options={'path':str(path),'manifest':manifest});batch=source.search(test['request']())
    return dict(status='synthetic_native_parser_only',file=str(path),manifest=str(directory/'manifest.json'),
        returned=batch.returned,source_id_namespaces=sorted({c.source_record_id.split('/')[0] for c in batch.candidates}),
        full_coverage=False,formal_records_saved=0,resources=source.statistics)


if __name__=='__main__':
    identity=uuid4().hex;root=Path('data/diagnostics')
    config=load_config('config');providers=load_provider_config('config');catalog=load_catalog('config')
    result=verify();result['cli_previews']=cli_previews(config,providers)
    result['supplier_scores']=[score(p,catalog.weights) for p in catalog.providers]
    result['quality']=quality_report(config,providers)
    result['synthetic_pbf_probe']=offline_pbf_probe(identity)
    path=root/f'task5_1_verification_{identity}.json';save_new(path,result)
    print(json.dumps(dict(evidence=str(path),preserved=result['all_historical_rows_exactly_unchanged'],
        database_files_identical=result['database_files_identical'],markers_unchanged=result['historical_markers_unchanged'],
        budgets_usage_unchanged=result['complete_usage_and_claims_unchanged'],supplier_scores=result['supplier_scores']),indent=2))
