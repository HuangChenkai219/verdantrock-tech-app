"""Scoped desktop experience, pure planning and existing business gates."""
from test_m3_2_publication import publication
from test_m2_1_provider import environment
from test_m3_api import headers
from test_m3_1_management import data
from test_m3_api import api
from test_m1_application import stores,permission,evidence
from uuid import uuid4

def test_existing_relationship_permission_is_reused_and_audited(api):
    service=api['lead'];place=service.query(__import__('verdantrock_leads.lead_collection.contracts',fromlist=['LeadQuery']).LeadQuery(provider='osm')).items[0]
    relation=service.propose_relationship(api['stores']['candidate_id'],place.id,permission())
    body=dict(candidate_id=relation['candidate_id'],place_id=place.id,permission_relationship_id=relation['relationship_id'],reason='Isolated existing permission reference only')
    key=str(uuid4());h=headers(api,'researcher',key=key,revision='0');c=api['client']
    row=data(c.post('/v1/experience/relationship-proposals',json=body,headers=h));assert row['revision']!='0'
    assert data(c.post('/v1/experience/relationship-proposals',json=body,headers=h))['revision']==row['revision']
    receipt=data(c.get('/v1/experience/relationship-operations/'+key,headers=headers(api,'researcher')));assert receipt['state']=='persisted'
    assert data(c.get('/v1/experience/relationship-operations/'+key,headers=headers(api)))['state']=='not_found'
    denied=c.post('/v1/experience/relationship-proposals',json={**body,'permission':{'review':'permitted'}},headers=h);assert denied.status_code==422
    result=data(c.post('/v1/reviews/relationships/'+relation['relationship_id'],json={'action':'defer','reason':'Isolated relationship needs independent evidence'},headers=headers(api,'researcher',key=str(uuid4()),revision=row['revision'])));assert result['status']=='deferred'

def test_summary_providers_and_pure_preview(publication):
    p=publication;c=p['client'];before=p['e']['service'].budget()
    summary=data(c.get('/v1/experience/summary?country_code=SG',headers=headers(p)))
    assert summary['network_requests']==0 and summary['today_added'] is None
    sources=data(c.get('/v1/experience/providers?country_code=SG',headers=headers(p)))
    assert sources['real_network_enabled'] is False and any(r['provider']=='sg_acra' for r in sources['items'])
    preview=data(c.post('/v1/experience/preview',json=dict(scope=p['e']['spec'].scope.model_dump(),limits=p['e']['spec'].limits.model_dump(mode='json'),configuration_ids=[r['id'] for r in p['records']]),headers=headers(p)))
    assert preview['plan']['actual_requests']==0 and preview['plan']['authorization_created'] is False
    assert p['e']['service'].budget()==before

def test_quality_and_scope_denial(publication):
    p=publication;c=p['client']
    assert c.get('/v1/experience/summary?country_code=MY',headers=headers(p)).status_code==403
    assert c.get('/v1/experience/providers?country_code=MY',headers=headers(p)).status_code==403
    assert c.post('/v1/experience/preview',json=dict(scope={**p['e']['spec'].scope.model_dump(),'country_code':'MY'}),headers=headers(p)).status_code==403

def test_quality_uses_license_gate_and_unknown_totals_remain_unknown(api,monkeypatch):
    row=data(api['client'].get('/v1/leads',headers=headers(api)))['items'][0]
    result=data(api['client'].get('/v1/experience/quality/'+row['id'],headers=headers(api)))
    assert result['quality_metrics'] is None and result['enrichment'] is None
    from verdantrock_leads.lead_collection.contracts import QueryPage
    monkeypatch.setattr(api['app'].state.leads,'query',lambda *a,**kw:QueryPage(items=[],total=None,partial=True))
    summary=data(api['client'].get('/v1/experience/summary?country_code=SG',headers=headers(api)))
    assert summary['candidate_count'] is None and summary['pending_review'] is None and summary['partial']
