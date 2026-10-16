"""Read-only source audit and non-executable trial proposal. No HTTP entry point."""
import argparse
import json
from pathlib import Path
import sqlite3

from verdantrock_leads.lead_collection.contracts import CollectionScope,LeadQuery,fingerprint
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.router import CountrySourceRouter
from verdantrock_leads.lead_collection.trial_preparation import BBOX,DATABASES,database_snapshot
from verdantrock_leads.b2b_sources.acra.network_environment import environment_snapshot
from verdantrock_leads.providers import STAC_URL,PLACE_DISCOVERY_COLUMNS

ROOT=Path(__file__).resolve().parents[1]


def audit(root=ROOT):
    app=LeadCollectionService(root/'data/leads.sqlite3',root/'data/osm_leads.sqlite3',config_dir=root/'config')
    registry=app.query(LeadQuery(country_code='SG',provider='sg_acra',limit=100))
    places={p:app.query(LeadQuery(country_code='SG',provider=p,limit=100)) for p in ('osm','overture')}
    candidates=[dict(candidate_id=r.candidate_id,company_name=r.fields.get('company_name'),
        uen=r.source_record_id,source_version=r.source_version,confirmations=r.confirmations,
        suggestions=app.suggestions(r.candidate_id),association_conclusion='unknown',
        missing_evidence=['SG map observation','independent legal-entity-to-place evidence']) for r in registry.items]
    with sqlite3.connect((root/'data/leads.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        retained=[dict(country=r[0],records=r[1],license=r[2],version=r[3]) for r in con.execute(
            'SELECT c.country_code,count(*),s.source_license,s.source_version FROM source_records s '
            'JOIN companies c ON c.internal_id=s.company_id WHERE s.source_provider="overture" '
            'GROUP BY c.country_code,s.source_license,s.source_version')]
    router=CountrySourceRouter(root/'config',root/'data/leads.sqlite3')
    proposed=router.plan(CollectionScope(country_code='SG',region='sg_west_tile8',
        industries=['ready_mix_concrete_manufacturer'],providers=['sg_acra','overture']))
    scope=dict(country='SG',region='sg_west_tile8',bbox=list(BBOX),provider='overture',
        collection='theme=places/type=place',release=None,columns=PLACE_DISCOVERY_COLUMNS,
        keywords=['ready mix concrete','precast concrete','concrete products','cement'],
        network_authorized=False,hard_limits_enforced=False,authorization_id=None,execution_id=None,
        assets=[],http_attempt_cap=24,received_byte_cap=33554432,decoded_byte_cap=16777216,
        candidate_scan_cap=5000,processed_place_cap=100,retries=0,fallbacks=0,
        metadata_endpoint=STAC_URL,asset_origin='https://overturemaps-us-west-2.s3.amazonaws.com',
        asset_prefix='/release/{locked_release}/theme=places/type=place/',
        estimated_provider_api_usd=0,asset_paths_pinned=False,derivative_and_display_rights_approved=False)
    return dict(actual_external_requests=0,databases_modified=False,synthetic=False,
        existing_data=dict(acra_candidates=len(candidates),candidates=candidates,
            sg_map_places={p:page.total for p,page in places.items()},registry_partial=registry.partial,
            overture_retained=retained,persistent_relationships=len(app.relationships()),
            real_association_suggestions=sum(len(r['suggestions']) for r in candidates),
            independently_confirmed_links=sum(r['status']=='confirmed' for r in app.relationships()),
            actual_production_confirmations=sum(r['confirmations']['production']=='confirmed' for r in candidates),
            sales_qualifications=sum(r['confirmations']['sales']=='approved' for r in candidates)),
        databases={name:database_snapshot(root/'data'/name) for name in DATABASES},
        environment=environment_snapshot(),router_plan=proposed.model_dump(mode='json'),
        proposal=dict(scope=scope,proposal_hash=fingerprint(scope),execution_ready=False,
            blockers=['new_live_authorization_required','current_release_and_asset_evidence_required',
                'wire_http_and_byte_accounting_required','reviewed_record_level_map_use_permission_required',
                'isolated_target_only_no_formal_writes'],
            note='Arrow legacy extraction counts logical queries, not wire HTTP; proposed caps are not yet enforced'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=audit()
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open('x',encoding='utf8') as stream:
            json.dump(result,stream,ensure_ascii=False,indent=2)
    print(json.dumps(dict(actual_external_requests=0,databases_modified=False,
        acra_candidates=result['existing_data']['acra_candidates'],sg_map_places=result['existing_data']['sg_map_places'],
        real_association_suggestions=result['existing_data']['real_association_suggestions'],
        recommended_provider='overture',execution_ready=False),ensure_ascii=False))


if __name__=='__main__':
    main()
