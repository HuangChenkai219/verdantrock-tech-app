"""Task5.2.5 offline initialization/planning evidence; networking is blocked."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import socket

import requests

from task5_acceptance import table_hashes,digest
from task5_2_live_acceptance import context,integrity,save_new
from verdantrock_leads.b2b_sources.acra.batch import BatchStore,load_batch_config,plan_batch
from verdantrock_leads.b2b_sources.acra.batch_cli import backup,seed_catalog

ROOT=Path('data/diagnostics');BASE=ROOT/'task5_2_5_baseline.json';FINAL=ROOT/'task5_2_5_integrity.json'


def blocked(*args,**kwargs):raise RuntimeError('network_blocked')
socket.socket.connect=blocked;socket.socket.connect_ex=blocked;requests.adapters.HTTPAdapter.send=blocked


def prepare():
    if BASE.exists():raise ValueError('baseline_already_exists')
    _,_,main,osm=context();profile=load_batch_config('config')
    before=dict(prepared_at=datetime.now(timezone.utc).isoformat(),central=table_hashes(main),osm=table_hashes(osm),
        osm_file=digest(osm),protected_files={str(p):digest(p) for p in [*Path('config').glob('*.yaml'),
            *Path('data/authorizations').glob('*.json'),*ROOT.glob('task5_2_4*.json'),*Path('.').glob('TASK5_2_4*_REPORT.md')]},
        backups=[backup(main),backup(osm)],checks={'central':integrity(main),'osm':integrity(osm)})
    required={'companies':5,'review_queue':41,'provider_identifiers':38,'field_evidence':33,
              'acra_candidates':2,'acra_calls':10,'acra_runs':6,'acra_observations':2}
    if any(len(before['central'][key])!=value for key,value in required.items()):raise ValueError('historical_count_mismatch')
    save_new(BASE,before)
    store=BatchStore(profile.database)
    if store.path.exists():raise ValueError('existing_sidecar_preserved')
    migration=store.initialize();seed_catalog(store,'config',profile)
    preview=plan_batch(store,profile,shards=['A'],codes=['23951'],sides=['primary'],max_tasks=1,request_budget=7,include_discovery=True)
    save_new(ROOT/'task5_2_5_pilot_dry_run.json',preview)
    comparisons=plan_batch(store,profile,shards=['A','C'],codes=['23951','23959'],sides=['primary','secondary'],max_tasks=8,request_budget=48)
    save_new(ROOT/'task5_2_5_multi_dry_run.json',comparisons)
    return dict(network_requests=0,migration=migration,preview=preview,multi_task_count=len(comparisons['tasks']))


def verify(persist=False):
    _,_,main,osm=context();before=json.loads(BASE.read_text(encoding='utf-8'))
    store=BatchStore(load_batch_config('config').database)
    with store.connect() as c:
        sidecar_integrity=c.execute('PRAGMA integrity_check').fetchone()[0]
        fk=len(c.execute('PRAGMA foreign_key_check').fetchall())
        revision=c.execute('SELECT version_num FROM alembic_version').fetchone()[0]
    result=dict(network_requests=0,central_rows_exact=table_hashes(main)==before['central'],
        osm_rows_exact=table_hashes(osm)==before['osm'],osm_file_exact=digest(osm)==before['osm_file'],
        protected_files_exact=all(Path(p).is_file() and digest(p)==value for p,value in before['protected_files'].items()),
        checks={'central':integrity(main),'osm':integrity(osm)},sidecar_integrity=sidecar_integrity,
        sidecar_foreign_key_errors=fk,sidecar_revision=revision,sidecar_http_calls=len(store.calls()),
        sidecar_real_changes=sum(not r['synthetic'] for r in store.changes()),
        central_counts={k:len(v) for k,v in table_hashes(main).items()})
    if (not all(result[key] for key in ('central_rows_exact','osm_rows_exact','osm_file_exact','protected_files_exact'))
            or result['sidecar_http_calls']!=0 or result['sidecar_real_changes']!=0 or sidecar_integrity!='ok' or fk):
        raise ValueError('integrity_failed')
    if persist:save_new(FINAL,result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','verify']);args=parser.parse_args()
    result=prepare() if args.stage=='prepare' else verify(persist=True)
    print(json.dumps(result,ensure_ascii=False,indent=2))
