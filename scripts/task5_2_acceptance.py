"""Offline migration/preservation evidence only. This script has no query stage."""
import argparse
import json
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
from task5_acceptance import table_hashes,digest,backup
from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.service import database_path,migrate
from verdantrock_leads.search_planning.rules import readonly
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.cli import preflight
from verdantrock_leads.b2b_sources.acra.quality import registry_quality

ROOT=Path('data/diagnostics')
BASE=ROOT/'task5_2_preservation_baseline.json'


def historical_files():
    paths=[p for p in ROOT.glob('*.json') if not p.name.startswith('task5_2')]
    paths.extend([Path('config/provider_limits.yaml'),Path('config/providers.yaml'),Path('config/google_validation.yaml'),
        Path('config/industries.yaml'),Path('config/scoring.yaml'),Path('config/global_catalog.yaml')])
    return {str(p):digest(p) for p in paths if p.is_file()}


def save_new(path,value):
    with path.open('x',encoding='utf-8') as f:json.dump(value,f,ensure_ascii=False,indent=2)


def prepare():
    if BASE.exists():raise ValueError('Baseline already exists; historical evidence preserved')
    app=load_config('config');providers=load_provider_config('config');main=database_path(app)
    osm=Path(providers.providers['osm'].options['database']);identity=uuid4().hex
    snapshot=dict(identity=identity,started_at=datetime.now(timezone.utc).isoformat(),
        historical_files=historical_files(),central=table_hashes(main),osm=table_hashes(osm),osm_file=digest(osm),
        backups=[backup(main,'task5_2_'+identity),backup(osm,'task5_2_'+identity)])
    save_new(BASE,snapshot)
    result=migrate(app);save_new(ROOT/'task5_2_migration.json',result)
    print(json.dumps(dict(stage='prepared',**result,network_requests=0)))


def verify():
    baseline=json.loads(BASE.read_text(encoding='utf-8'));app=load_config('config');providers=load_provider_config('config')
    paths={'central':database_path(app),'osm':Path(providers.providers['osm'].options['database'])}
    checks={}
    for scope,path in paths.items():
        current=table_hashes(path)
        with readonly(path) as con:
            checks[scope]=dict(integrity=con.execute('PRAGMA integrity_check').fetchone()[0],
                foreign_key_errors=len(con.execute('PRAGMA foreign_key_check').fetchall()),
                revision=con.execute('SELECT version_num FROM alembic_version').fetchone()[0],
                old_tables_exactly_unchanged={table:rows==current.get(table) for table,rows in baseline[scope].items()},
                counts={table:len(rows) for table,rows in current.items()})
    all_preserved=all(all(c['old_tables_exactly_unchanged'].values()) for c in checks.values())
    result=dict(databases=checks,all_old_tables_exactly_unchanged=all_preserved,
        historical_markers_and_config_exactly_unchanged=historical_files()==baseline['historical_files'],
        osm_file_identical=digest(paths['osm'])==baseline['osm_file'],network_api_requests=0,
        preflight=preflight(load_acra('config'),paths['central']),quality=registry_quality(paths['central'],load_acra('config')))
    save_new(ROOT/f'task5_2_verification_{uuid4().hex}.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not all_preserved or not result['historical_markers_and_config_exactly_unchanged'] or not result['osm_file_identical']:raise ValueError('Preservation failed')


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['prepare','verify']);args=p.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    {'prepare':prepare,'verify':verify}[args.stage]()
