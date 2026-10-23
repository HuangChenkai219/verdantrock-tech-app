"""Opt-in isolated relationship fixture, never a production permission issuer."""
from datetime import datetime,timedelta,timezone
import json

def prepare(directory):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery,RelationshipPermission,stable_id
    from verdantrock_leads.multi_source.types import Candidate
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.lead_collection.bridges import session_at
    service=LeadCollectionService(directory/'leads.sqlite3',directory/'osm_leads.sqlite3',allow_writes=True)
    candidate=service.query(LeadQuery(country_code='SG',provider='sg_acra')).items[0]
    with session_at(service.database) as session:
        row,_,_=service.registry.read(session,candidate.candidate_id);uen=row.uen
    place=Candidate(source_provider='osm',source_record_id='d15-isolated-fixture',source_version='fixture-1',source_license='ODbL-1.0',
        source_url='https://example.invalid/d15-isolated-place',country_code='SG',region='ISOLATED fixture',
        company_name='SYNTHETIC D15 PLACE — NO REAL ASSOCIATION',metadata={'synthetic':True,'fixture_only':True},latitude=None,longitude=None)
    ODbLStore(directory/'osm_leads.sqlite3').save(place,{'industry_category':'ready_mix_concrete_manufacturer','status':'review'},'D15 FIXTURE ONLY')
    permission=RelationshipPermission(persistence='permitted',review='permitted',csv_export='denied',basis_url='https://example.invalid/d15-fixture-permission',
        basis_reference='ISOLATED TECHNICAL FIXTURE; no real source or business permission',reviewer='ISOLATED D15 FIXTURE',
        reviewed_at=datetime.now(timezone.utc)-timedelta(seconds=1),expires_at=datetime.now(timezone.utc)+timedelta(hours=1))
    relation=service.propose_relationship(candidate.candidate_id,stable_id('map_place','osm',place.source_record_id),permission)
    (directory/'d15-fixtures.json').write_text(json.dumps(dict(candidate_id=candidate.candidate_id,lead_id=candidate.id,uen=uen,
        relationship_id=relation['relationship_id'],place_id=relation['place_id'],synthetic_place=True,production_permission=False)),encoding='utf-8')
