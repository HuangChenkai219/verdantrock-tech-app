"""Offline reproducible validation of preserved core data and source trial statistics."""
import argparse
import json
from pathlib import Path
import sqlite3
from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.service import database_path,compare_sources
from verdantrock_leads.multi_source.usage import UsageLedger
from verdantrock_leads.multi_source.odbl_store import ODbLStore
from verdantrock_leads.classifier import classify
from verdantrock_leads.rules import rule_hash


def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--config-dir",default="config")
    parser.add_argument("--before",help="Task 3 original SQLite backup")
    parser.add_argument("--output",default="data/diagnostics/task3_acceptance_evidence.json")
    parser.add_argument("--overwrite",action="store_true")
    args=parser.parse_args()
    config=load_config(args.config_dir)
    providers=load_provider_config(args.config_dir)
    path=database_path(config)
    backups=sorted((path.parent/'backups').glob('task3_pre_0003_*.sqlite3'))
    before=Path(args.before) if args.before else backups[0] if backups else None
    if before is None or not before.exists():parser.error('Specify an existing --before backup')
    output=Path(args.output)
    if output.exists() and not args.overwrite:parser.error('Output exists; choose another path or pass --overwrite')
    evidence={'before':str(before),'formal_database':str(path),'core_tables':{}}
    with sqlite3.connect(before) as old,sqlite3.connect(path) as current:
        tables=[row[0] for row in old.execute("SELECT name FROM sqlite_master WHERE type='table' AND name!='alembic_version'")]
        for table in tables:
            # Table names come from our database schema, not external source data.
            a=old.execute('SELECT * FROM "'+table+'" ORDER BY 1').fetchall()
            b=current.execute('SELECT * FROM "'+table+'" ORDER BY 1').fetchall()
            evidence['core_tables'][table]={'before':len(a),'after':len(b),'identical':a==b}
        evidence['integrity']=current.execute('PRAGMA integrity_check').fetchone()[0]
        evidence['revision']=current.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        evidence['retained_google_place_ids']=current.execute("SELECT count(*) FROM provider_identifiers WHERE provider='google_places'").fetchone()[0]
        evidence['restricted_sources_in_central']=current.execute("SELECT count(*) FROM source_records WHERE source_provider!='overture'").fetchone()[0]
    evidence['usage']=UsageLedger(path,initialize=False).summary()
    evidence['comparison']=compare_sources(config,providers)
    osm_path=Path(providers.providers['osm'].options['database'])
    evidence['osm_summary']=({key:value for key,value in ODbLStore(osm_path).quality_report().items() if key!='records'}
                             if osm_path.exists() else {'status':'unavailable'})
    if osm_path.exists():
        # Replay retained REAL OSM observations; no API call or rewrite of source data.
        matches=[classify(c.model_copy(update={'company_name':c.company_name or ''}),config.industries,
                         config.scoring,config.taxonomy_map,config.roles) for c in ODbLStore(osm_path).records()]
        evidence['osm_current_rules_replay']={'rule_hash':rule_hash(config),'record_count':len(matches),
            'industry_candidates':sum(m.status in {'matched','review'} for m in matches),
            'rule_review':sum(m.status=='review' for m in matches),'excluded':sum(m.status=='excluded' for m in matches),
            'scope':'retained_real_observations_reclassified_offline_no_network'}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    preserved=all(item['identical'] for item in evidence['core_tables'].values())
    print(json.dumps({'output':str(output),'core_tables_identical':preserved,'integrity':evidence['integrity'],
                      'usage':evidence['usage'],'osm_summary':evidence['osm_summary']},ensure_ascii=True,indent=2))
    return 0 if preserved and evidence['integrity']=='ok' and not evidence['restricted_sources_in_central'] else 1


if __name__=='__main__':
    raise SystemExit(main())
