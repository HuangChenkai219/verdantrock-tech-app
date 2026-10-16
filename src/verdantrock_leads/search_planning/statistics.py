"""Source-scoped quality summaries. Map facilities are not verified company entities."""
from pathlib import Path
import json
from .rules import readonly
from ..config import Config
from ..multi_source.config import ProviderConfig
from ..multi_source.service import database_path


def regional_statistics(config: Config,providers: ProviderConfig,country: str,area: str | None=None) -> dict:
    path=database_path(config);companies=[];runs=[];coverage=[];reviews=0
    if path.exists():
        with readonly(path) as con:
            con.row_factory=__import__('sqlite3').Row
            tables={r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'companies' in tables:
                companies=[dict(r) for r in con.execute('SELECT c.*,v.industry_relevance AS human_industry,v.existence AS human_existence,v.contact AS human_contact FROM companies c LEFT JOIN company_verifications v ON v.company_id=c.internal_id WHERE c.country_code=?'+(' AND c.region=?' if area else ''),[country]+([area] if area else []))]
                ids=[r['internal_id'] for r in companies]
                if ids:reviews=con.execute('SELECT count(*) FROM review_queue WHERE status=\'open\' AND candidate_company_id IN ('+','.join('?' for _ in ids)+')',ids).fetchone()[0]
            if 'provider_runs' in tables:
                for row in con.execute('SELECT * FROM provider_runs ORDER BY started_at'):
                    params=json.loads(row['parameters_json'])
                    if params.get('country_code')==country and (not area or params.get('region')==area):
                        runs.append({'run_id':row['id'],'provider':row['provider'],'started_at':row['started_at'],'ended_at':row['ended_at'],
                            'status':row['status'],'scope':{k:params.get(k) for k in ('bbox','boundary_id','boundary_license','region')},
                            'statistics':json.loads(row['statistics_json']),'error_code':row['error_code']})
            if 'scan_jobs' in tables:
                for row in con.execute('SELECT * FROM scan_jobs WHERE country_code=?'+(' AND region=?' if area else ''),[country]+([area] if area else [])):
                    tiles=[dict(t) for t in con.execute('SELECT status,scanned,inside,matched,duplicates,reviews,decoded_bytes,bbox_json FROM scan_tiles WHERE job_id=?',(row['id'],))]
                    coverage.append({'job_id':row['id'],'source_version':row['source_version'],'status':row['status'],
                        'region':row['region'],'boundary_id':row['boundary_id'],'boundary_license':row['boundary_license'],
                        'completed_tiles':sum(t['status']=='completed' for t in tiles),'tile_count':len(tiles),
                        'latest_tile_attempts_raw_read':sum(t['scanned'] for t in tiles),
                        'latest_tile_attempts_inside':sum(t['inside'] for t in tiles),
                        'latest_tile_attempts_candidates':sum(t['matched'] for t in tiles),
                        'decoded_bytes':sum(t['decoded_bytes'] for t in tiles),
                        'unfinished_ranges':[json.loads(t['bbox_json']) for t in tiles if t['status']!='completed']})
    osm={'record_count':0,'industry_candidates':0,'pending_review':0,'industry_confirmed':0,'existence_confirmed':0,
         'confirmed_valid_customers':0,'entity_count':None,'website_present':0,'phone_present':0,'email_present':0,
         'license':'ODbL-1.0','attribution':'© OpenStreetMap contributors','scope':'retained tagged facilities, not all companies'}
    osm_path=Path(providers.providers['osm'].options.get('database','data/osm_leads.sqlite3'))
    if osm_path.exists():
        with readonly(osm_path) as con:
            for identity,raw,industry,existence in con.execute('SELECT source_record_id,content_json,industry_review,existence_review FROM osm_records'):
                data=json.loads(raw)
                if data.get('country_code')!=country or (area and data.get('region')!=area):continue
                assessment=con.execute('SELECT assessment_json FROM osm_assessments WHERE source_record_id=? ORDER BY measured_at DESC LIMIT 1',(identity,)).fetchone()
                a=json.loads(assessment[0]) if assessment else {}
                osm['record_count']+=1;osm['industry_candidates']+=a.get('status') in {'matched','review'}
                osm['pending_review']+=industry=='unknown';osm['industry_confirmed']+=industry=='confirmed';osm['existence_confirmed']+=existence=='confirmed'
                osm['confirmed_valid_customers']+=industry=='confirmed' and existence=='confirmed'
                for field in ('website','phone','email'):osm[field+'_present']+=bool(data.get(field))
    return {'country_code':country,'region':area,'company_entities':len(companies),
        'industry_candidates_in_company_table':len(companies),'pending_associated_review_items':reviews,
        'industry_human_confirmed':sum(r['human_industry']=='confirmed' for r in companies),
        'existence_human_confirmed':sum(r['human_existence']=='confirmed' for r in companies),
        'confirmed_valid_customers':sum(r['human_industry']=='confirmed' and r['human_existence']=='confirmed' for r in companies),
        'contact_completeness':{f:sum(bool(r[f]) for r in companies) for f in ('website','phone','email')},
        'contacts_are_human_verified':False,'osm_facilities':osm,'provider_runs':runs,'legacy_scan_coverage':coverage,
        'raw_count_note':'Per-run reads may overlap; do not sum them into unique companies or regional totals',
        'precision':None,'recall':None,'evaluation_note':'No complete reliable human labels for these scopes'}


def historical_dependency(config: Config,providers: ProviderConfig,kind: str,identity: str,catalog) -> bool:
    if kind=='industry':return False  # Legacy category identities are independent; new planner rules checked separately.
    country=catalog.country(identity).code if kind=='country' else catalog.area(identity).country_code
    area=None if kind=='country' else catalog.area(identity).name
    report=regional_statistics(config,providers,country,area)
    return bool(report['company_entities'] or report['osm_facilities']['record_count'] or report['provider_runs'] or report['legacy_scan_coverage'])
