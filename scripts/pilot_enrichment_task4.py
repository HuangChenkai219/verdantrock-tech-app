"""Real retained-candidate pilot; no Google calls and no unlicensed page extraction.

YTL terms were inspected on 2026-10-12 at the official terms URL. They grant
informational non-commercial/personal use, not this commercial CRM reuse. This
pilot records that gate and awaits independent permission; it never downloads
company HTML as an enrichment input or invents missing websites.
"""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sqlalchemy.orm import Session
from verdantrock_leads.config import load_config
from verdantrock_leads.storage import make_engine
from verdantrock_leads.multi_source.service import migrate,database_path
from verdantrock_leads.enrichment.service import EnrichmentService
from verdantrock_leads.enrichment.config import load_enrichment_config
from verdantrock_leads.enrichment.cli import osm_pilot_candidates
from verdantrock_leads.enrichment.quality import quality_report
from verdantrock_leads.enrichment.models import WebsitePermission
from sqlalchemy import select


def snapshots(path):
    with sqlite3.connect(f'file:{path.resolve().as_posix()}?mode=ro',uri=True) as con:
        result={}
        for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            rows=con.execute(f'SELECT * FROM "{table}"').fetchall()
            result[table]=hashlib.sha256(json.dumps(sorted(rows,key=repr),ensure_ascii=False,default=str).encode()).hexdigest()
        return result,con.execute('PRAGMA integrity_check').fetchone()[0]


def backup(path,folder,identity):
    output=folder/f'task4_before_{identity}_{path.name}'
    with sqlite3.connect(path) as source,sqlite3.connect(output) as target:
        source.backup(target)
        if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('backup_failed')
    return str(output)


def main():
    root=Path(__file__).resolve().parents[1];config=load_config(root/'config');db=database_path(config)
    osm=root/'data/osm_leads.sqlite3';folder=root/'data/diagnostics';folder.mkdir(parents=True,exist_ok=True)
    identity=str(uuid4());marker=folder/'task4_real_pilot_claimed.json'
    with marker.open('x',encoding='utf-8') as stream:
        json.dump({'pilot_id':identity,'authorization':'User Task 4 existing 5 Overture and 1 OSM facility only',
            'google_requests':0,'website_extraction_requires_permission':True,'max_companies':5,'max_facilities':1,
            'created_at':datetime.now(timezone.utc).isoformat()},stream)
    before,integrity=snapshots(db);osm_before,osm_integrity=snapshots(osm)
    osm_bytes=hashlib.sha256(osm.read_bytes()).hexdigest()
    protected=[root/'.env',root/'config/providers.yaml',root/'config/provider_limits.yaml',root/'config/provider_field_policies.yaml']
    protected+=list(folder.glob('task3*authorization.json'))+list(folder.glob('task3*claimed.json'))
    protected_hash={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected if p.exists()}
    backups=root/'data/backups';backups.mkdir(parents=True,exist_ok=True)
    backups_written=[backup(p,backups,identity) for p in (db,osm)]
    migration=migrate(config)
    facilities=osm_pilot_candidates(osm)
    if len(facilities)>1:raise ValueError('pilot_scope_changed')
    with Session(make_engine(config.app.database_url)) as session:
        svc=EnrichmentService(session,load_enrichment_config(root/'config'))
        candidates=[x for x in svc.list_companies() if x['country_code']=='MY' and x['region']=='Kuala Lumpur']
        if len(candidates)!=5:raise ValueError('pilot_scope_changed')
        runs=[];backfill_count=0
        for item in candidates:
            with session.begin_nested():
                backfill_count+=svc.backfill_existing(item['company_id'])
                svc.discover(item['company_id'])
                for w in session.scalars(select(WebsitePermission).where(WebsitePermission.company_id==item['company_id'])):
                    if w.website_url=='https://www.ytl.com/':
                        svc.permit(w.id,'Task4 source rights audit',
                            'Official terms grant non-commercial/personal information use; commercial CRM permission has not been established',
                            'https://www.ytl.com/termsconditions/',access='unknown',storage='denied')
                def forbidden_wire(url):raise AssertionError('pilot_network_gate_violation')
                runs.append(svc.run(item['company_id'],wire=forbidden_wire))
            session.commit()
        quality=quality_report(svc,facilities)
    after,after_integrity=snapshots(db);osm_after,after_osm_integrity=snapshots(osm)
    protected_unchanged=all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in protected_hash.items())
    preserved={t:after.get(t)==h for t,h in before.items() if t!='alembic_version'}
    checks={'old_tables_preserved':all(preserved.values()),'old_table_checks':preserved,
        'osm_records_preserved':osm_before==osm_after,'osm_file_bytes_unchanged':osm_bytes==hashlib.sha256(osm.read_bytes()).hexdigest(),
        'credential_budget_policy_authorization_files_unchanged':protected_unchanged,
        'formal_integrity_before':integrity,'formal_integrity_after':after_integrity,
        'osm_integrity_before':osm_integrity,'osm_integrity_after':after_osm_integrity}
    # Additional review items are allowed; preserve every original review row, not total hash.
    with sqlite3.connect(backups_written[0]) as original,sqlite3.connect(db) as current:
        rows=original.execute('select * from review_queue').fetchall()
        checks['old_review_rows_preserved']=all(current.execute('select * from review_queue where id=?',(r[0],)).fetchone()==r for r in rows)
        checks['old_tables_preserved']=all(v for k,v in preserved.items() if k!='review_queue') and checks['old_review_rows_preserved']
        checks['google_identifier_count']=current.execute("select count(*) from provider_identifiers where provider='google_places'").fetchone()[0]
        checks['google_attempts_before']=original.execute("select count(*) from provider_usage where provider='google_places'").fetchone()[0]
        checks['google_attempts_after']=current.execute("select count(*) from provider_usage where provider='google_places'").fetchone()[0]
    result={'pilot_id':identity,'recorded_at':datetime.now(timezone.utc).isoformat(),
        'execution_kind':'real_retained_candidates_no_synthetic_business_data',
        'website_page_requests':sum(x['requests'] for x in runs),'paid_api_requests':0,'estimated_cost_usd':0,
        'license_check':'Official YTL terms inspected through documentation browsing; no company content copied into evidence',
        'terms_url':'https://www.ytl.com/termsconditions/','terms_checked_on':'2026-10-12',
        'migration':migration,'backups':backups_written,'candidates':candidates,'isolated_osm_facilities':facilities,
        'runs':runs,'legacy_fields_linked':backfill_count,'quality':quality,'preservation':checks}
    output=folder/f'task4_real_pilot_{identity}.json'
    with output.open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
    print(json.dumps({'evidence_file':str(output),'quality':quality,'preservation':checks},ensure_ascii=False,indent=2))
    return 0 if checks['old_tables_preserved'] and checks['osm_file_bytes_unchanged'] and protected_unchanged else 1


if __name__=='__main__':
    try:raise SystemExit(main())
    except FileExistsError:print('task4_pilot_marker_or_output_exists');raise SystemExit(1)
