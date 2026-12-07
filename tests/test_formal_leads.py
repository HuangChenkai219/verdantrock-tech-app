from datetime import datetime, timedelta, timezone
import sqlite3
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from verdantrock_crm.models import CustomerWrite, LeadLinkWrite
from verdantrock_crm.repository import CrmRepository
from verdantrock_crm.service import CrmService
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.api.formal_lead_routes import install
from verdantrock_leads.lead_collection.contracts import stable_id
from verdantrock_leads.lead_collection.formal_leads import DestinationReview, FormalLeadService
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService


def key():
    return str(uuid4())


@pytest.fixture
def workflow(tmp_path):
    management = ManagementService.create(tmp_path / 'management.sqlite3', isolated_root=tmp_path)
    owner = management.bootstrap_employee(EmployeeWrite(issuer='https://formal.fixture.invalid', subject='test-owner',
        display_name='Isolated fixture owner', role='admin', countries=['SG']))
    employee = Principal(employee_id=owner['id'],role='admin',countries=['SG'])
    entity = stable_id('registered_entity','SG-ACRA','202600001A')
    now = [datetime(2026,11,29,tzinfo=timezone.utc)]
    datasets = ['d_c0650f23e94c42e7a20921f4c5b75c24']
    observations = dict(enterprise_id=entity,country_code='SG',uen='202600001A',name='Fixture Concrete Pte Ltd',
                        dataset_ids=datasets,source_revision='fixture-1',identity_confirmed=True,
                        commercial_relevance=True,identity_conflict=False,synthetic=True)
    def create_formal(management):
        return FormalLeadService(management, lambda id: observations if id==entity else None,
                                  verify_owner=lambda _: owner,clock=lambda: now[0],synthetic=True)
    formal = create_formal(management)
    def create_crm(formal, repository):
        crm = CrmService(repository,employee_directory=lambda _: [owner],lead_projection=formal.projection)
        formal.crm_status = crm.active_lead_customer
        return crm
    repository = CrmRepository.create(tmp_path / 'crm.sqlite3',isolated_root=tmp_path)
    crm = create_crm(formal,repository)
    review = DestinationReview(dataset_id=datasets[0],review_reference='test:fixture-external-rights',
        expires_at=now[0]+timedelta(days=7),lead_fields=['name','registration_id'])
    return employee,entity,now,observations,formal,review,crm,create_formal,create_crm


def admit(formal, employee, entity, operation=None):
    return formal.admit(employee,entity,operation or key(),formal.preview(employee,entity)['revision'],confirmed=True)


def test_formal_conversion_and_restart_have_one_enterprise_and_one_customer(workflow,tmp_path):
    employee,entity,_,_,formal,review,crm,create_formal,create_crm=workflow
    assert formal.preview(employee,entity)['blocked_reason']=='lead_destination_rights_required'
    formal.review_destination(employee,key(),review)
    operation=key()
    receipt=admit(formal,employee,entity,operation)
    assert admit(formal,employee,entity,operation)==receipt
    lead=receipt['id']
    assert formal.list(employee)['items'][0]['id']==lead
    assert not formal.get(employee,lead)['crm_eligible']
    command=LeadLinkWrite(lead_id=lead,confirmed=True,reason='Isolated conversion')
    with pytest.raises(ValueError,match='source_ineligible'):
        crm.link(employee,key(),command)
    formal.review_destination(employee,key(),review.model_copy(update={'crm_fields':['name','registration_id']}))
    transfer=key()
    link=crm.link(employee,transfer,command)
    assert crm.link(employee,transfer,command)==link
    assert link['value']['enterprise_id']==entity
    customer=link['value']['customer_id']
    assert formal.get(employee,lead)['customer_id']==customer
    assert formal.get(employee,lead)['state']=='converted'
    assert formal.workbench_counts(employee)==dict(formal_leads=1,converted_leads=1,formal_counts_partial=False)
    with pytest.raises(ValueError,match='lead_already_linked'):
        crm.link(employee,key(),command)

    reopened=create_formal(ManagementService(formal.management.path,isolated_root=tmp_path))
    reopened_crm=create_crm(reopened,CrmRepository(crm.repository.path,isolated_root=tmp_path))
    assert reopened.operation(employee,operation)==receipt
    assert reopened_crm.operation(employee,transfer)['result']==link
    assert reopened_crm.customers(employee,country_code='SG')['total']==1
    assert reopened_crm.get_customer(employee,customer)['value']['provenance']['enterprise_id']==entity
    with formal.management.connect() as con:
        data=con.execute("SELECT value FROM objects WHERE kind='formal_lead_admission'").fetchone()[0]
    assert 'Fixture Concrete' not in data and '202600001A' not in data


def test_revocation_expiry_and_material_change_remove_destination_access(workflow):
    employee,entity,now,observations,formal,review,crm,*_=workflow
    review=review.model_copy(update={'crm_fields':['name','registration_id']})
    formal.review_destination(employee,key(),review)
    lead=admit(formal,employee,entity)['id']
    link=crm.link(employee,key(),LeadLinkWrite(lead_id=lead,confirmed=True,reason='Isolated conversion'))
    customer=link['value']['customer_id']
    observations['name']='Fixture New Name Pte Ltd'
    observations['source_revision']='fixture-2'
    with pytest.raises(ValueError,match='source_fields_denied'):
        crm.get_customer(employee,customer)
    assert formal.get(employee,lead)['name']=='Fixture New Name Pte Ltd'
    now[0]=review.expires_at
    assert formal.get(employee,lead)['state']=='needs_recheck'
    assert formal.get(employee,lead)['name'] is None
    assert formal.workbench_counts(employee)==dict(formal_leads=0,converted_leads=0,formal_counts_partial=False)
    assert formal.list(employee,text='Fixture')['total']==0
    renewed=review.model_copy(update={'expires_at':now[0]+timedelta(days=1)})
    formal.review_destination(employee,key(),renewed)
    formal.review_destination(employee,key(),renewed,revoke=True)
    assert formal.projection(lead,employee)['prefills']=={}
    assert crm.customers(employee,country_code='SG')['total']==0


def test_formal_pages_recheck_only_visible_rows_and_batch_name_search(workflow):
    employee,entity,now,first,formal,review,*_=workflow
    second_uen = '202600002B'
    second_entity = stable_id('registered_entity','SG-ACRA',second_uen)
    second = dict(first,enterprise_id=second_entity,uen=second_uen,name='Fixture Precast Pte Ltd')
    observations = {entity:first,second_entity:second}
    formal.source = observations.get
    formal.review_destination(employee,key(),review.model_copy(update={'crm_fields':['name','registration_id']}))
    first_lead = admit(formal,employee,entity)['id']
    second_lead = admit(formal,employee,second_entity)['id']

    source_reads, crm_reads = [], []

    def load(entities):
        source_reads.append(entities)
        return observations

    def linked(_, lead_id):
        crm_reads.append(lead_id)
        return None

    formal.source_many, formal.crm_status = load, linked
    first_page = formal.list(employee,limit=1)
    assert first_page['total'] == 2 and first_page['next_offset'] == 1
    assert first_page['items'][0]['id'] == second_lead
    assert source_reads == [(second_entity,)] and crm_reads == [second_lead]
    second_page = formal.list(employee,offset=1,limit=1)
    assert second_page['next_offset'] is None and second_page['items'][0]['id'] == first_lead

    results = formal.list(employee,text='CONCRETE')
    assert results['total'] == 1 and results['items'][0]['id'] == first_lead
    assert source_reads[-1] == (second_entity,entity)
    assert crm_reads == [second_lead,first_lead,first_lead]

    now[0] = review.expires_at
    assert formal.list(employee,text='CONCRETE')['items'] == []
    assert formal.list(employee,offset=1,limit=1)['items'][0]['name'] is None
    assert crm_reads == [second_lead,first_lead,first_lead]


def test_admission_and_conversion_rollback_before_commit(workflow):
    employee,entity,_,_,formal,review,crm,*_=workflow
    formal.review_destination(employee,key(),review.model_copy(update={'crm_fields':['name','registration_id']}))
    operation=key()
    with formal.management.connect(True) as con:
        con.execute("CREATE TRIGGER fail_admission BEFORE INSERT ON commands BEGIN SELECT RAISE(ABORT,'fixture'); END")
    with pytest.raises(sqlite3.IntegrityError):admit(formal,employee,entity,operation)
    assert formal.list(employee)['total']==0
    with pytest.raises(ApiError,match='not_found'):formal.operation(employee,operation)
    with formal.management.connect(True) as con:con.execute('DROP TRIGGER fail_admission')
    lead=admit(formal,employee,entity,operation)['id']
    command=LeadLinkWrite(lead_id=lead,confirmed=True,reason='Isolated conversion')
    transfer=key()
    with crm.repository.connect(True) as con:
        con.execute("CREATE TRIGGER fail_transfer BEFORE INSERT ON crm_receipts BEGIN SELECT RAISE(ABORT,'fixture'); END")
    with pytest.raises(sqlite3.IntegrityError):crm.link(employee,transfer,command)
    assert crm.customers(employee,country_code='SG')['total']==0
    assert crm.operation(employee,transfer) is None
    assert formal.get(employee,lead)['state']=='prospect'
    with crm.repository.connect(True) as con:con.execute('DROP TRIGGER fail_transfer')
    crm.link(employee,transfer,command)
    assert formal.get(employee,lead)['state']=='converted'


def test_link_existing_only_when_its_reliable_identifier_matches(workflow):
    employee,entity,_,_,formal,review,crm,*_=workflow
    formal.review_destination(employee,key(),review.model_copy(update={'crm_fields':['name','registration_id']}))
    lead=admit(formal,employee,entity)['id']
    plain=CustomerWrite(name='Fixture Concrete Pte Ltd',country_code='SG',owner_id=employee.employee_id)
    same_name=crm.write_customer(employee,key(),plain)
    with pytest.raises(ValueError,match='identity_conflict'):
        crm.link(employee,key(),LeadLinkWrite(lead_id=lead,customer_id=same_name['id'],confirmed=True,reason='Isolated'))
    verified=crm.write_customer(employee,key(),plain.model_copy(update={'registration_id':'202600001A'}))
    with pytest.raises(ValueError,match='duplicate_customer'):
        crm.link(employee,key(),LeadLinkWrite(lead_id=lead,confirmed=True,reason='Isolated'))
    row=crm.link(employee,key(),LeadLinkWrite(lead_id=lead,customer_id=verified['id'],confirmed=True,reason='Isolated'))
    assert row['value']['customer_id']==verified['id'] and row['value']['enterprise_id']==entity
    assert crm.customers(employee,country_code='SG')['total']==2


def test_conflicting_identity_unapproved_dataset_and_owner_mismatch_are_rejected(workflow):
    employee,entity,_,observations,formal,review,*_=workflow
    formal.review_destination(employee,key(),review)
    before=formal.preview(employee,entity)['revision']
    observations['identity_conflict']=True
    with pytest.raises(ApiError,match='revision_conflict'):
        formal.admit(employee,entity,key(),before,confirmed=True)
    assert formal.preview(employee,entity)['blocked_reason']=='identity_conflict'
    observations['identity_conflict']=False
    observations['dataset_ids'].append('d_'+'a'*32)
    assert formal.preview(employee,entity)['blocked_reason']=='lead_destination_rights_required'
    observations['dataset_ids'].pop()
    formal.verify_owner=lambda _:None
    with pytest.raises(ApiError,match='owner_session_required'):admit(formal,employee,entity)


def test_followup_history_is_idempotent_revision_checked_and_destination_filtered(workflow,tmp_path):
    employee,entity,now,_,formal,review,_,create_formal,_=workflow
    formal.review_destination(employee,key(),review)
    lead=admit(formal,employee,entity)['id']
    initial=formal.followups(employee,lead)
    assert initial['stage']=='new' and initial['priority']=='normal' and initial['items']==[]
    first=dict(stage='contacted',priority='high',outcome='contact_made',next_followup_on='2026-12-02')
    op=key()
    receipt=formal.follow_up(employee,lead,op,initial['revision'],first)
    assert formal.follow_up(employee,lead,op,initial['revision'],first)==receipt
    assert formal.followup_operation(employee,op)==receipt
    with pytest.raises(ApiError,match='operation_conflict'):
        formal.follow_up(employee,lead,op,initial['revision'],dict(first,priority='low'))
    with pytest.raises(ApiError,match='revision_conflict'):
        formal.follow_up(employee,lead,key(),initial['revision'],first)
    current=formal.followups(employee,lead)
    assert current['stage']=='contacted' and current['priority']=='high' and len(current['items'])==1
    second=dict(stage='waiting',priority='normal',outcome='no_reply',next_followup_on=None)
    formal.follow_up(employee,lead,key(),current['revision'],second)
    assert formal.list(employee,stage='waiting',priority='normal',sort='priority')['items'][0]['id']==lead
    assert formal.list(employee,stage='contacted')['items']==[]
    reopened=create_formal(ManagementService(formal.management.path,isolated_root=tmp_path))
    history=reopened.followups(employee,lead,limit=1)
    assert history['items'][0]['outcome']=='no_reply' and history['next_offset']==1
    assert reopened.followups(employee,lead,limit=1,offset=1)['items'][0]['outcome']=='contact_made'
    assert reopened.get(employee,lead)['state']=='prospect'
    now[0]=review.expires_at
    assert reopened.get(employee,lead)['follow_up_stage'] is None
    assert reopened.list(employee,stage='waiting')['items']==[]
    with pytest.raises(ApiError,match='lead_destination_rights_required'):
        reopened.followups(employee,lead)
    with pytest.raises(ApiError,match='lead_destination_rights_required'):
        reopened.follow_up(employee,lead,key(),history['revision'],second)


def test_batch_admission_checks_rights_identity_independent_evidence_and_replays_receipt(workflow):
    employee,entity,_,observations,formal,review,crm,*_=workflow
    second_uen='202600002A'
    second_id=stable_id('registered_entity','SG-ACRA',second_uen)
    second=dict(observations,enterprise_id=second_id,uen=second_uen,identity_conflict=True,
                automatic_commercial_relevance=True)
    formal.admission_cohort=lambda: {entity:observations,second_id:second}
    formal.review_destination(employee,key(),review)
    report=formal.batch_preview(employee)
    assert report['eligible']==0
    assert report['blocked']=={'identity_conflict':1,'independent_business_evidence_required':1}
    observations['automatic_commercial_relevance']=True
    report=formal.batch_preview(employee)
    assert report['eligible']==1
    formal.review_destination(employee,key(),review,revoke=True)
    with pytest.raises(ApiError,match='revision_conflict'):
        formal.admit_batch(employee,key(),report['revision'],confirmed=True)
    formal.review_destination(employee,key(),review)
    report=formal.batch_preview(employee)
    operation=key()
    result=formal.admit_batch(employee,operation,report['revision'],confirmed=True)
    assert result['admitted']==1 and result['blocked']=={'identity_conflict':1}
    assert formal.batch_operation(employee,operation)==result
    assert formal.admit_batch(employee,operation,report['revision'],confirmed=True)==result
    assert formal.batch_preview(employee)['existing']==1
    assert formal.list(employee)['total']==1 and crm.customers(employee,country_code='SG')['total']==0
    observations['automatic_commercial_relevance']=False
    lead_id=result['items'][0]['id']
    assert formal.get(employee,lead_id)['state']=='needs_recheck'
    assert formal.projection(lead_id,employee)['blocked_reason']=='independent_business_evidence_required'
    assert formal.list(employee,text='concrete')['total']==0
    with pytest.raises(ApiError,match='independent_business_evidence_required'):
        formal.followups(employee,lead_id)


def test_batch_admission_http_reconciles_original_operation(workflow):
    employee,entity,_,observations,formal,review,*_=workflow
    observations['automatic_commercial_relevance']=True
    formal.admission_cohort=lambda: {entity:observations}
    formal.review_destination(employee,key(),review)
    app=FastAPI()

    @app.exception_handler(ApiError)
    async def handled(_,error):
        return JSONResponse({'error':error.code},status_code=error.status)

    def require(permission):
        def principal(request:Request):
            if permission=='sales_review' and not request.headers.get('x-test-actor'):
                raise ApiError('forbidden',403)
            return employee
        return principal

    install(app,require=require,ok=lambda _,data:dict(api_version='lead-http.v1',request_id=key(),data=data),
            service=formal,allow_admission=True)
    operation=key()
    path='/v1/formal-leads/batch-admission'
    headers={'X-Test-Actor':'fixture-owner','Idempotency-Key':operation}
    with TestClient(app) as client:
        assert client.get(path).status_code==403
        assert client.post(path,headers=headers,json={'confirmed':True}).status_code==428
        preview=client.get(path,headers=headers)
        assert preview.json()['data']['eligible']==1
        headers['If-Match']=preview.headers['ETag']
        assert client.post(path,headers=headers,json={'confirmed':False}).status_code==422
        committed=client.post(path,headers=headers,json={'confirmed':True})
        assert committed.status_code==201 and committed.headers['X-Operation-Id']==operation
        receipt=committed.json()['data']
        assert receipt['admitted']==1 and receipt['items'][0]['id']==formal._lead_id(entity)
        assert client.get(path+'/operations/'+operation,headers=headers).json()['data']==receipt
        assert client.post(path,headers=headers,json={'confirmed':True}).json()['data']==receipt


@pytest.mark.parametrize('allow_admission',[True,False])
def test_formal_http_route_uses_etag_owner_and_exact_write_envelope(workflow,allow_admission):
    employee,entity,_,_,formal,review,*_=workflow
    formal.review_destination(employee,key(),review)
    app=FastAPI()
    @app.exception_handler(ApiError)
    async def handled(_,error):return JSONResponse({'error':error.code},status_code=error.status)
    def require(permission):
        def principal(request:Request):
            if permission=='sales_review' and request.headers.get('x-test-actor')!='fixture-owner':
                raise ApiError('forbidden',403)
            return employee
        return principal
    def ok(request,data):
        envelope = dict(api_version='lead-http.v1',request_id=key(),data=data)
        return JSONResponse(envelope,headers={'Cache-Control':'no-store'})
    install(app,require=require,ok=ok,service=formal,allow_admission=allow_admission)
    client=TestClient(app)
    path=f'/v1/formal-leads/{entity}'
    preview=client.get(path+'/admission')
    operation=key()
    headers={'If-Match':preview.headers['ETag'],'Idempotency-Key':operation}
    assert client.post(path+'/admit',headers=headers,json={'confirmed':True}).status_code==403
    headers['x-test-actor']='fixture-owner'
    assert client.post(path+'/admit',headers=headers,json={'confirmed':True,'name':'injected'}).status_code==422
    response=client.post(path+'/admit',headers=headers,json={'confirmed':True})
    assert response.status_code==(201 if allow_admission else 403)
    if allow_admission:
        assert response.headers['X-Operation-Id']==operation
        assert client.get('/v1/formal-leads/operations/'+operation,headers=headers).json()['data']==response.json()['data']
    else:
        response_id=admit(formal,employee,entity)['id']
    lead_id=response.json()['data']['id'] if allow_admission else response_id
    detail=client.get(f'/v1/formal-leads/{lead_id}',headers=headers)
    assert detail.headers['ETag']=='"'+detail.json()['data']['revision']+'"'
    assert detail.headers['Cache-Control']=='no-store'
    summary=client.get('/v1/formal-leads',headers=headers).json()['data']
    assert summary['export_blocked_reason']=='export_denied'
    assert formal.projection(lead_id,employee,purpose='csv')['prefills']=={}
    followups=f'/v1/formal-leads/{lead_id}/followups'
    page=client.get(followups,headers=headers)
    assert page.status_code==200
    payload=dict(stage='qualifying',priority='high',outcome='internal_review',next_followup_on='2026-12-02')
    follow_key=key()
    follow_headers={'If-Match':page.headers['ETag'],'Idempotency-Key':follow_key,'x-test-actor':'fixture-owner'}
    assert client.post(followups,headers={'x-test-actor':'fixture-owner'},json=payload).status_code==(428 if allow_admission else 403)
    assert client.post(followups,headers=follow_headers,json=dict(payload,note='private')).status_code==422
    result=client.post(followups,headers=follow_headers,json=payload)
    assert result.status_code==(201 if allow_admission else 403)
    if allow_admission:
        assert result.headers['X-Operation-Id']==follow_key
        receipt=result.json()['data']
        assert client.get('/v1/formal-leads/followup-operations/'+follow_key,headers=follow_headers).json()['data']==receipt
        assert client.post(followups,headers=follow_headers,json=payload).json()['data']==receipt
        assert client.post(followups,headers=follow_headers,json=dict(payload,priority='low')).json()['error']=='operation_conflict'
        next_headers=follow_headers | {'Idempotency-Key':key()}
        assert client.post(followups,headers=next_headers,json=payload).json()['error']=='revision_conflict'
        interim=client.get(followups,headers=headers)
        assert interim.headers['ETag']!=page.headers['ETag']
        assert len(interim.json()['data']['items'])==1
        next_headers['If-Match']=interim.headers['ETag']
        second=dict(payload,stage='new',priority='normal',next_followup_on=None)
        assert client.post(followups,headers=next_headers,json=second).status_code==201
        latest=client.get(followups,headers=headers,params={'limit':1}).json()['data']
        previous=client.get(followups,headers=headers,params={'limit':1,'offset':latest['next_offset']}).json()['data']
        assert latest['next_offset']==1 and latest['items'][0]['stage']=='new'
        assert previous['next_offset'] is None and previous['items'][0]['next_followup_on']=='2026-12-02'
        assert previous['items'][0]['priority']=='high' and previous['items'][0]['outcome']=='internal_review'
