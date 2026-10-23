"""E-teams draft mapping is a read-only, blocked projection, never a push."""
import hashlib
from uuid import uuid4

from test_m3_api import api, headers
from test_m1_application import stores


def body(api, **changes):
    row=api['client'].get('/v1/leads?provider=sg_acra',headers=headers(api)).json()['data']['items'][0]
    return dict(lead_id=row['id'],mapping_version='eteams.draft.v1',mapping={'name':'customer_name','country_code':'country_code'})|changes


def test_preview_requires_independent_sales_permission_not_review(api):
    client=api['client'];payload=body(api)
    assert client.post('/v1/experience/eteams-preview',json=payload).status_code==401
    assert client.post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'researcher')).status_code==403
    assert client.post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'readonly')).status_code==403


def test_blocked_preview_has_no_payload_send_receipt_or_database_mutation(api):
    payload=body(api);path=api['settings'].database;before=hashlib.sha256(path.read_bytes()).hexdigest()
    result=api['client'].post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'sales'))
    assert result.status_code==200,result.text
    data=result.json()['data']
    assert data['blocked'] and not data['transmitted'] and not data['request_saved']
    assert data['network_requests']==0 and data['payload_preview'] is None
    assert data['operation_receipt'] is None
    assert data['source_eligible'] is False and data['source_blocked_reason']=='sales_not_eligible'
    assert 'eteams_connection_unconfigured' in data['blocked_reasons']
    assert 'destination_rights_unverified' in data['blocked_reasons']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==before
    assert 'SYNTHETIC' not in result.text and 'rights_json' not in result.text
    assert api['client'].post('/v1/experience/eteams-send',json=payload,headers=headers(api)).status_code==404


def test_preview_mapping_closed_schema_and_country_scope(api):
    client=api['client'];payload=body(api)
    for change in ({'mapping_version':'anything'}, {'mapping':{'email':'contact_email'}},
        {'mapping':{'name':'email'}},{'mapping':{'name':'country_code'}},{'endpoint':'https://provider.invalid'},
        {'token':'secret'}, {'actor':'spoofed'}):
        assert client.post('/v1/experience/eteams-preview',json=payload|change,headers=headers(api)).status_code==422
    for identity in api['identities']:
        if identity.principal.role=='sales':identity.principal.countries=['MY']
    assert client.post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'sales')).status_code==403
    assert client.post('/v1/experience/eteams-preview',json=payload|{'lead_id':str(uuid4())},headers=headers(api)).status_code==404


def test_sales_eligible_source_still_cannot_emit_external_payload_or_claim_sync(api):
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from verdantrock_leads.b2b_sources.acra.service import ACRAService
    from verdantrock_leads.enrichment.service import EnrichmentService
    from verdantrock_leads.enrichment.evidence import EvidenceManager
    from verdantrock_leads.enrichment.models import FieldEvidence
    with Session(api['stores']['engine']) as session,session.begin():
        service=ACRAService(session,api['stores']['config']);candidate_id=api['stores']['candidate_id']
        company_id=service.promote(candidate_id,'fixture-owner','Admit isolated test registration')
        service.review(candidate_id,'industry','confirmed','fixture-owner','Isolated industry evidence','https://example.invalid/products')
        service.review(candidate_id,'production','confirmed','fixture-owner','Isolated production evidence','https://example.invalid/production')
        EnrichmentService(session).verify_company(company_id,'existence','confirmed','fixture-owner',
            'Isolated existence evidence','https://example.invalid/identity')
        service.review(candidate_id,'sales','confirmed','fixture-owner','Independent isolated sales approval','https://example.invalid/approval')
        evidence=session.scalar(select(FieldEvidence).where(FieldEvidence.company_id==company_id))
        EvidenceManager(session).decide(evidence.evidence_id,'accept','fixture-owner','Permitted registered name')
    payload=body(api);before=hashlib.sha256(api['settings'].database.read_bytes()).hexdigest()
    result=api['client'].post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'sales'))
    assert result.status_code==200,result.text
    data=result.json()['data']
    assert data['source_eligible'] and data['source_blocked_reason'] is None
    assert all(item['source_available'] for item in data['mapping'])
    assert data['blocked'] and data['payload_preview'] is None and data['transmitted'] is False
    assert hashlib.sha256(api['settings'].database.read_bytes()).hexdigest()==before
    api['app'].state.leads.registry.config.rights.crm_storage='denied'
    revoked=api['client'].post('/v1/experience/eteams-preview',json=payload,headers=headers(api,'sales')).json()['data']
    assert revoked['source_blocked_reason']=='rights_denied' and not revoked['source_eligible']
    assert not any(item['source_available'] for item in revoked['mapping'])
