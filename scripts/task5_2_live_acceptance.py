"""One authorized ACRA pilot; snapshots and aggregate evidence, never raw responses.

prepare/verify are offline. execute is permanently one-shot for this authorization.
"""
from collections import Counter
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import re
from uuid import uuid4
from sqlalchemy.orm import Session
from sqlalchemy import select
from task5_acceptance import table_hashes, digest, backup
from task5_2_acceptance import historical_files
from verdantrock_leads.config import load_config
from verdantrock_leads.storage import make_engine
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.service import database_path
from verdantrock_leads.environment import read_credential
from verdantrock_leads.search_planning.rules import readonly
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.cli import preflight
from verdantrock_leads.b2b_sources.acra.adapter import ACRAAdapter, parse_metadata, valid_uen
from verdantrock_leads.b2b_sources.acra.db import ACRACall, ACRARun
from verdantrock_leads.b2b_sources.acra.models import ACRAEnterprise
from verdantrock_leads.b2b_sources.acra.quality import registry_quality
from verdantrock_leads.b2b_sources.acra.service import Authorization, config_hash, pilot_plan

ROOT=Path('data/diagnostics')
BASE=ROOT/'task5_2_live_baseline.json'
GUARD=ROOT/'task5_2_live_execution_claimed.json'
RESULT=ROOT/'task5_2_live_result.json'
VERIFY=ROOT/'task5_2_live_verification.json'
EXPECTED='d_c0650f23e94c42e7a20921f4c5b75c24'


def save_new(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,indent=2)


def context():
    app=load_config('config');config=load_acra('config');providers=load_provider_config('config')
    return app,config,database_path(app),Path(providers.providers['osm'].options['database'])


def authorize_scope(config) -> None:
    if (config.dataset(config.pilot.shard).dataset_id!=EXPECTED or config.pilot.shard!='C'
        or config.pilot.code!='23951' or config.ssic_version!='2025'
        or config.pilot.sides!=['primary','secondary'] or config.limits.maximum_requests!=3
        or config.limits.maximum_records!=20 or config.limits.page_size!=10
        or config.limits.timeout_seconds>20 or config.limits.max_duration_seconds>90
        or config.limits.min_interval_seconds<3.5 or config.rights.fields!=['company_name']):
        raise ValueError('Authorized scope differs from configuration')


def integrity(path: Path) -> dict:
    with readonly(path) as con:
        return dict(integrity=con.execute('PRAGMA integrity_check').fetchone()[0],
            foreign_key_errors=len(con.execute('PRAGMA foreign_key_check').fetchall()),
            revision=con.execute('SELECT version_num FROM alembic_version').fetchone()[0])


def prepare() -> None:
    if BASE.exists() or GUARD.exists():raise ValueError('Existing trial evidence preserved')
    app,config,main,osm=context();authorize_scope(config)
    check=preflight(config,main)
    if not check['offline_ready']:raise ValueError('Offline preflight failed')
    checks={'central':integrity(main),'osm':integrity(osm)}
    if any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values()):raise ValueError('Integrity check failed')
    identity=uuid4().hex;authorization=Authorization(authorization_id='acra_task5_2_'+identity,
        actor='Current human user',reference='Explicit Task5.2 live authorization in this conversation: C / 23951 primary and secondary; 3 calls including metadata; 20 rows; no retries/paging/other sources',
        issued_at=datetime.now(timezone.utc),config_hash=config_hash(config),maximum_requests=3,maximum_records=20)
    auth_path=Path('data/authorizations')/(authorization.authorization_id+'.json')
    snapshot=dict(identity=identity,prepared_at=datetime.now(timezone.utc).isoformat(),authorization_file=str(auth_path),
        central=table_hashes(main),osm=table_hashes(osm),osm_file=digest(osm),historical_files=historical_files(),
        old_authorizations={str(p):digest(p) for p in Path('data/authorizations').glob('*.json')},
        checks=checks,preflight=check,backups=[backup(main,'acra_live_'+identity),backup(osm,'acra_live_'+identity)])
    save_new(BASE,snapshot);save_new(auth_path,authorization.model_dump(mode='json'))
    print(json.dumps(dict(stage='prepared',identity=identity,authorization_file=str(auth_path),backups=snapshot['backups'],
        offline_ready=True,network_requests=0)))


def safe_label(value):
    return value if isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9 ._()'/:+-]{1,200}",value) else None


class AggregateAuditAdapter(ACRAAdapter):
    """Ephemeral UEN sets become counts only; private fields are never copied."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.metadata_evidence={};self.page_evidence=[];self.uen_sets={}

    def metadata(self,dataset_id):
        payload=self.client.get('metadata',dataset_id)
        data=payload.get('data') if isinstance(payload.get('data'),dict) else {}
        meta=data.get('columnMetadata') if isinstance(data.get('columnMetadata'),dict) else {}
        labels=meta.get('metaMapping') if isinstance(meta.get('metaMapping'),dict) else {}
        self.metadata_evidence=dict(dataset_id=safe_label(data.get('datasetId')),name=safe_label(data.get('name')),
            format=safe_label(data.get('format')),updated_at=safe_label(data.get('lastUpdatedAt')),
            managed_by=safe_label(data.get('managedBy')),column_count=len(meta.get('order',[])),
            column_keys=[safe_label(k) for k in meta.get('order',[]) if safe_label(k)],
            column_labels={k:safe_label(v.get('columnTitle')) for k,v in labels.items() if safe_label(k) and isinstance(v,dict)},
            configured_ssic_version=self.config.ssic_version,ssic_version_asserted_by_metadata=False)
        schema=parse_metadata(payload,dataset_id)
        self.metadata_evidence.update(schema_valid=True,resolved_field_ids=schema.columns,
            source_release=schema.release_at.isoformat() if schema.release_at else None)
        return schema

    def parse_page(self,payload,schema,**kwargs):
        side=kwargs['side'];raw_result=payload.get('result',{})
        rows=raw_result.get('records',[]) if isinstance(raw_result,dict) else []
        rows=rows if isinstance(rows,list) else []
        uens={r.get(schema.columns['uen']) for r in rows if isinstance(r,dict)
            and isinstance(r.get(schema.columns['uen']),str) and valid_uen(r[schema.columns['uen']])}
        self.uen_sets[side]=uens
        page=dict(side=side,received_records=len(rows),distinct_valid_uen=len(uens),
            valid_uen_records=sum(isinstance(r,dict) and isinstance(r.get(schema.columns['uen']),str)
                and valid_uen(r[schema.columns['uen']]) for r in rows),
            exact_filter_matches=sum(isinstance(r,dict) and r.get(schema.columns[side+'_ssic_code'])==kwargs['code'] for r in rows))
        self.page_evidence.append(page)
        records,stats=super().parse_page(payload,schema,**kwargs)
        page.update(valid_active_corporate_records=len(records),**stats)
        return records,stats

    def aggregate(self) -> dict:
        sets=list(self.uen_sets.values())
        return dict(metadata=self.metadata_evidence,pages=self.page_evidence,
            distinct_received_valid_uen=len(set().union(*sets)) if sets else None,
            primary_secondary_duplicate_uen=len(self.uen_sets['primary'] & self.uen_sets['secondary'])
                if {'primary','secondary'}<=self.uen_sets.keys() else None,
            valid_uen_records=sum(p['valid_uen_records'] for p in self.page_evidence) if sets else None)


def verify(*,persist=True) -> dict:
    baseline=json.loads(BASE.read_text(encoding='utf-8'));app,config,main,osm=context()
    current=table_hashes(main);old=baseline['central'];allowed_additions={'review_queue',*[t for t in current if t.startswith('acra_')]}
    old_preserved={t:not(Counter(rows)-Counter(current.get(t,[]))) for t,rows in old.items()}
    untouched={t:rows==current.get(t) for t,rows in old.items() if t not in allowed_additions}
    checks={'central':integrity(main),'osm':integrity(osm)}
    result=dict(old_central_rows_preserved=all(old_preserved.values()),untouched_tables_exact=all(untouched.values()),
        central_table_checks=old_preserved,old_markers_and_config_exact=historical_files()==baseline['historical_files'],
        old_authorizations_preserved=all(Path(p).is_file() and digest(p)==h for p,h in baseline['old_authorizations'].items()),
        osm_rows_exact=table_hashes(osm)==baseline['osm'],osm_file_identical=digest(osm)==baseline['osm_file'],checks=checks,
        central_counts={t:len(rows) for t,rows in current.items()},quality=registry_quality(main,config),network_requests=0)
    if not all(result[k] for k in ('old_central_rows_preserved','untouched_tables_exact','old_markers_and_config_exact',
        'old_authorizations_preserved','osm_rows_exact','osm_file_identical')):raise ValueError('History preservation failed')
    if any(c['integrity']!='ok' or c['foreign_key_errors'] for c in checks.values()):raise ValueError('Integrity failed')
    if persist:save_new(VERIFY,result)
    return result


def execute() -> None:
    from verdantrock_leads.multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if GUARD.exists() or RESULT.exists():raise ValueError('Trial already claimed; no retry authorized')
    baseline=json.loads(BASE.read_text(encoding='utf-8'));app,config,main,osm=context();authorize_scope(config)
    if not preflight(config,main)['offline_ready']:raise ValueError('Offline preflight failed')
    verify(persist=False)
    authorization=Authorization.model_validate_json(Path(baseline['authorization_file']).read_text(encoding='utf-8'))
    save_new(GUARD,dict(authorization_id=authorization.authorization_id,claimed_at=datetime.now(timezone.utc).isoformat(),
        maximum_requests=3,maximum_records=20,retries=0,automatic_paging=False))
    import verdantrock_leads.b2b_sources.acra.service as service
    audits=[]
    def factory(*args,**kwargs):
        adapter=AggregateAuditAdapter(*args,**kwargs);audits.append(adapter);return adapter
    # Capture aggregate acceptance evidence while reusing the exact tested pilot service.
    service.ACRAAdapter=factory
    engine=make_engine(app.app.database_url)
    try:
        result=service.execute_pilot(engine,config,authorization,credential=read_credential(config.credential_env),osm_database=osm)
        result['acceptance_audit']=audits[0].aggregate() if audits else {}
        with Session(engine) as session:
            result['calls']=[dict(sequence=c.sequence,operation=c.operation,dataset_id=c.dataset_id,
                parameters=json.loads(c.parameters_json),http_status=c.http_status,status=c.status,
                response_bytes=c.response_bytes,started_at=c.started_at,ended_at=c.ended_at)
                for c in session.scalars(select(ACRACall).where(ACRACall.run_id==result['run_id']).order_by(ACRACall.sequence))]
        save_new(RESULT,result)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:engine.dispose()


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','execute','verify']);args=parser.parse_args()
    if args.stage=='verify':print(json.dumps(verify(),ensure_ascii=False,indent=2))
    else:{'prepare':prepare,'execute':execute}[args.stage]()
