"""Prepare isolated desktop/API validation copies; never starts a server or Worker."""
from datetime import datetime,timedelta,timezone
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

from verdantrock_leads.api.contracts import ApiSettings
from verdantrock_leads.api.auth import Principal,DevelopmentIdentity
from verdantrock_leads.worker.service import WorkerService

ROOT=Path(__file__).resolve().parents[1]


def prepare(directory:Path,*,port=8765,fresh_business=False,fresh_osm=False):
    directory=directory.resolve()
    if not directory.is_relative_to(ROOT/'data/test_tmp'):
        raise ValueError('isolated_directory_required')
    directory.mkdir(parents=True,exist_ok=False)
    for name in ('leads.sqlite3','osm_leads.sqlite3'):
        if name=='osm_leads.sqlite3' and fresh_osm is True:
            from verdantrock_leads.multi_source.odbl_store import ODbLStore
            ODbLStore(directory/name)
            continue
        if name=='leads.sqlite3' and fresh_business is True:
            from verdantrock_leads.config import load_config
            from verdantrock_leads.multi_source.service import migrate
            config=load_config(ROOT/'config');config.app.database_url='sqlite:///'+(directory/name).as_posix()
            migrate(config)
            continue
        source=sqlite3.connect((ROOT/'data'/name).as_uri()+'?mode=ro',uri=True)
        target=sqlite3.connect(directory/name)
        try:
            source.execute('PRAGMA query_only=ON');source.backup(target)
        finally:
            target.close();source.close()
    worker=WorkerService.create(directory/'worker.sqlite3')
    settings=ApiSettings(mode='development',isolated_root=directory,database=directory/'leads.sqlite3',
        osm_database=directory/'osm_leads.sqlite3',worker_database=worker.path,config_dir=ROOT/'config',port=port)
    expires=datetime.now(timezone.utc)+timedelta(hours=8)
    identities=[];sessions={}
    for role in ('admin','researcher','sales','readonly'):
        token=secrets.token_urlsafe(32)
        sessions[role]=token
        identities.append(DevelopmentIdentity(token_sha256=hashlib.sha256(token.encode()).hexdigest(),
            principal=Principal(employee_id='dev-'+role,role=role,countries=['SG']),expires_at=expires).model_dump(mode='json'))
    def write(name,value):
        with (directory/name).open('x',encoding='utf-8') as stream:
            json.dump(value,stream,indent=2)
    write('settings.json',settings.model_dump(mode='json'))
    write('identities.json',identities)
    write('dev-sessions.json',dict(development_only=True,expires_at=expires.isoformat(),tokens=sessions))
    write('example-plan.json',dict(scope=dict(country_code='SG',region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'],purposes=['registry_identity'],providers=['fixture']),
        provider='fixture',handler='offline_fixture',schedule=dict(timezone='Asia/Singapore',
        local_time='09:00:00',anchor_date=datetime.now(timezone.utc).date().isoformat())))
    return dict(status='isolated_prepared',real_network_enabled=False,formal_databases_modified=False,
        directory=str(directory),expires_at=expires.isoformat(),worker_authorizations_created=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True);parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    try:
        print(json.dumps(prepare(args.directory,port=args.port),indent=2))
    except Exception:
        print(json.dumps({'error_code':'isolated_preparation_failed'}));raise SystemExit(2)
