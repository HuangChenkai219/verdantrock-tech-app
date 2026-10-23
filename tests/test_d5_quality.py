"""Only stored, independently permitted company results are projected."""
import hashlib
import json
from uuid import uuid4
from datetime import datetime,timezone,timedelta

from sqlalchemy.orm import Session
from test_m1_application import stores
from test_m3_api import api, headers
from verdantrock_leads.models import Company,BusinessLocation,SourceRecord,IndustryAssessment
from verdantrock_leads.enrichment.models import EnrichmentRun
from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission
from verdantrock_leads.b2b_sources.models import RightsGrant


def licensed(api,country='SG'):
    now=datetime.now(timezone.utc)
    with Session(api['stores']['engine']) as session,session.begin():
        company=Company(company_name='SYNTHETIC LICENSED COMPANY',normalized_name='synthetic licensed',country_code=country,updated_at=now)
        session.add(company);session.flush();location=BusinessLocation(company_id=company.internal_id,latitude=1.2,longitude=103.5)
        session.add(location);session.flush()
        session.add(SourceRecord(company_id=company.internal_id,location_id=location.id,source_provider='overture',source_record_id='fixture-place',source_version='2026-09-23.0',source_license='CDLA-Permissive-2.0',source_metadata_json=json.dumps([{'property':'','license':'CDLA-Permissive-2.0'}]),dedupe_reason='no corroborated duplicate',extracted_at=now))
        session.add(IndustryAssessment(source_provider='overture',source_record_id='fixture-place',rule_hash='a'*64,score=70,status='review',role='producer',evidence_json='["SECRET_CLASSIFICATION"]'))
        session.add(EnrichmentRun(company_id=company.internal_id,status='extracted_pending_review',metrics_json=json.dumps({'requests':1,'pages':1,'phone_count':1,'identity':{'secret':'SECRET_METRICS'},'url':'https://secret.invalid'})))
    grant=RightsGrant(provider_id='overture',product_id='places',dataset_id='2026-09-23.0',contract_reference='SECRET_CONTRACT',license_url='https://cdla.dev/permissive-2-0/',countries=['SG','MY'],identity_kinds=['place'],fields=['company_name'],commercial_internal='permitted',b2b_prospecting='permitted',crm_storage='permitted',retention='permitted',reviewer='fixture',reviewed_at=now-timedelta(minutes=1))
    permission=OvertureMapPermission(source_version='2026-09-23.0',grant=grant,map_api='permitted',synthetic=True)
    api['app'].state.leads.overture.permission=permission
    from verdantrock_leads.lead_collection.contracts import stable_id
    return stable_id('map_place','overture','fixture-place'),permission


def test_quality_stored_results_are_safe_and_immutable(api):
    identity,_=licensed(api);path=api['settings'].database;before=hashlib.sha256(path.read_bytes()).hexdigest()
    result=api['client'].get('/v1/experience/quality/'+identity,headers=headers(api))
    assert result.status_code==200
    data=result.json()['data']
    assert data['blocked_reason'] is None
    assert data['stored_classifications'][0]['score']==70
    assert data['duplicate_decision']['items'][0]['reason_code']=='no_corroborated_duplicate'
    assert data['enrichment']['runs'][0]['counts']['requests']==1
    for secret in ('SECRET_METRICS','SECRET_CLASSIFICATION','SECRET_CONTRACT','metrics_json','https://secret.invalid'):
        assert secret not in result.text
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before


def test_quality_country_current_rights_and_expiry_close_projection(api):
    identity,permission=licensed(api)
    permission.grant.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    data=api['client'].get('/v1/experience/quality/'+identity,headers=headers(api)).json()['data']
    assert data['quality_metrics'] is None and data['enrichment'] is None and data['stored_classifications']==[]
    assert data['blocked_reason']=='source_rights_denied'


def test_quality_missing_independent_license_and_country_denied(api):
    row=api['client'].get('/v1/leads?provider=sg_acra',headers=headers(api)).json()['data']['items'][0]
    data=api['client'].get('/v1/experience/quality/'+row['id'],headers=headers(api)).json()['data']
    assert data['quality_metrics'] is None and data['enrichment'] is None and data['duplicate_decision'] is None
    identity,_=licensed(api,'MY')
    assert api['client'].get('/v1/experience/quality/'+identity,headers=headers(api)).status_code==403


def test_quality_destination_gate_and_missing_schema_are_explicit(api):
    import sqlite3
    identity,permission=licensed(api)
    permission.map_api='denied'
    result=api['client'].get('/v1/experience/quality/'+identity,headers=headers(api)).json()['data']
    assert result['blocked_reason']=='source_rights_denied' and result['stored_classifications']==[]
    assert result['source_version'] is None and result['field_evidence']=={}
    permission.map_api='permitted'
    with sqlite3.connect(api['settings'].database) as con:con.execute('DROP TABLE field_evidence')
    result=api['client'].get('/v1/experience/quality/'+identity,headers=headers(api)).json()['data']
    assert result['blocked_reason']=='stored_results_unavailable' and result['enrichment'] is None and result['quality_metrics'] is None
