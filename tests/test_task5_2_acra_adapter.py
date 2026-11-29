"""Synthetic protocol fixtures; no live business API calls or real entities."""
import json
from datetime import datetime, timezone
import pytest
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.adapter import ACRAAdapter, ACRAError, parse_metadata, parse_discovery
from verdantrock_leads.b2b_sources.acra.ssic import assess_ssic
from verdantrock_leads.b2b_sources.acra.transport import BoundedClient

DATASET='d_c0650f23e94c42e7a20921f4c5b75c24'
NOW=datetime(2026,10,12,tzinfo=timezone.utc)
LABELS={'uen':'Uen','entity_name':'Entity Name','entity_type_description':'Entity Type Description',
    'entity_status_description':'Entity Status Description','registration_incorporation_date':'Registration Incorporation Date',
    'primary_ssic_code':'Primary Ssic Code','primary_ssic_description':'Primary Ssic Description',
    'secondary_ssic_code':'Secondary Ssic Code','secondary_ssic_description':'Secondary Ssic Description'}

def metadata():
    return {'code':0,'data':{'datasetId':DATASET,'createdAt':'2017-06-13T00:00:00Z',
        'name':"ACRA Information on Corporate Entities ('C')",'format':'CSV','lastUpdatedAt':'2026-09-16T00:00:00Z',
        'managedBy':'ACRA','coverageStart':'1970-01-01','coverageEnd':'2026-09-16',
        'columnMetadata':{'order':list(LABELS),'map':dict(LABELS),
            'metaMapping':{k:{'name':k,'columnTitle':v,'dataType':1,'index':str(i)} for i,(k,v) in enumerate(LABELS.items())}}},'errorMsg':''}

def row(**changes):
    r=dict(uen='202612345A',entity_name='SYNTHETIC CONCRETE PTE. LTD.',entity_type_description='Local Company',
        entity_status_description='Live Company',registration_incorporation_date='2026-01-02',primary_ssic_code='23951',
        primary_ssic_description='Manufacture of ready-mix concrete',secondary_ssic_code='na',secondary_ssic_description='na',
        street_name='PRIVATE ADDRESS MUST NOT SURVIVE',email='personal@example.invalid',officer_name='PRIVATE PERSON')
    r.update(changes);return r

def page(rows,total=None):
    return {'success':True,'result':{'resource_id':DATASET,'fields':[{'id':k,'type':'text'} for k in LABELS],
        'records':rows,'limit':10,'total':len(rows) if total is None else total,'_links':{'next':'https://untrusted.invalid/api?secret=x'}}}

def adapter():
    return ACRAAdapter(load_acra('config'), synthetic=True)

def test_metadata_resolves_actual_column_ids_not_guessed_keys():
    m=metadata();m['data']['columnMetadata']['metaMapping']['primary_code_actual']=m['data']['columnMetadata']['metaMapping'].pop('primary_ssic_code')
    m['data']['columnMetadata']['map']['primary_code_actual']=m['data']['columnMetadata']['map'].pop('primary_ssic_code')
    schema=parse_metadata(m,DATASET)
    params=adapter().search_parameters(schema,side='primary',code='23951',limit=10,offset=0)
    assert json.loads(params['filters'])=={'primary_code_actual':'23951'}
    assert 'PRIVATE' not in params['fields'] and 'street_name' not in params['fields']
    assert params['sort']=='uen asc' and params['resource_id']==DATASET

def test_filters_reject_multiple_codes_and_uncertain_status_or():
    a=adapter();schema=parse_metadata(metadata(),DATASET)
    with pytest.raises(ValueError):a.search_parameters(schema,side='primary',code=['23951','23959'],limit=10,offset=0)
    with pytest.raises(ValueError):a.search_parameters(schema,side='other',code='23951',limit=10,offset=0)

def test_missing_primary_or_secondary_schema_stops_before_query():
    m=metadata();del m['data']['columnMetadata']['map']['secondary_ssic_code'];del m['data']['columnMetadata']['metaMapping']['secondary_ssic_code']
    with pytest.raises(ACRAError,match='schema_changed'):parse_metadata(m,DATASET)

def test_mapping_discards_private_unknown_fields_and_keeps_nulls():
    records,stats=adapter().parse_page(page([row()]),parse_metadata(metadata(),DATASET),side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    r=records[0]
    assert r.registration_number=='202612345A' and r.synthetic
    assert r.registration_status=='Live Company' and r.incorporation_date.isoformat()=='2026-01-02'
    assert set(r.facts)=={'company_name'} and r.latitude is None and r.longitude is None
    assert r.secondary_ssic_code is None and r.contact_confirmation=='unknown' and r.existence_confirmation=='unknown'
    assert 'PRIVATE' not in r.model_dump_json() and 'personal@example' not in r.model_dump_json()
    assert stats['returned']==1 and stats['has_more'] is False

@pytest.mark.parametrize('code,description,version,want',[
    ('23951','Manufacture of ready-mix concrete','2025','possible'),
    ('43904','Production of pre-cast components','2025','material_unconfirmed'),
    ('23993','Manufacture of non-structural pre-cast components','2025','material_unconfirmed'),
    ('23993','Manufacture of other insulation products','2020','not_target'),
    ('23994','Manufacture of asphalt premix','2025','not_target'),
    ('23994','Manufacture of non-structural pre-cast components','2020','material_unconfirmed'),
    ('23951','Retail of fashion clothes','2025','description_conflict'),
    ('46633','Wholesale of structural clay and concrete products','2025','related_supplier'),
])
def test_ssic_uses_version_description_and_role(code,description,version,want):
    result=assess_ssic(load_acra('config'),primary=(code,description),secondary=(None,None),version=version)
    assert result['status']==want and result['production_confirmation']=='unknown'

def test_secondary_target_not_lost_when_primary_is_contractor():
    r=assess_ssic(load_acra('config'),primary=('41001','General contractors'),secondary=('23951','Manufacture of ready-mix concrete'),version='2025')
    assert r['status']=='possible' and r['matches'][0]['side']=='secondary'

def test_server_filter_mismatch_is_not_silently_accepted():
    with pytest.raises(ACRAError,match='filter_unverified'):
        adapter().parse_page(page([row(primary_ssic_code='99999')]),parse_metadata(metadata(),DATASET),side='primary',code='23951',limit=10,offset=0,observed_at=NOW)

def test_invalid_single_row_does_not_lose_other_records():
    records,stats=adapter().parse_page(page([row(uen='BAD'),row(),row(uen='202612346B',entity_type_description='Business')]),parse_metadata(metadata(),DATASET),side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    assert len(records)==1 and stats['invalid']==1 and stats['personal_scope_excluded']==1

def test_response_pagination_never_follows_untrusted_links():
    records,stats=adapter().parse_page(page([row()],total=50),parse_metadata(metadata(),DATASET),side='primary',code='23951',limit=10,offset=0,observed_at=NOW)
    assert stats['has_more'] and stats['next_offset']==1 and 'untrusted' not in str(stats)


def test_exact_identity_uses_nine_resolved_fields_and_never_sends():
    schema=parse_metadata(metadata(),DATASET)
    a=adapter()
    params=a.identity_parameters(schema,uen='202612345A')
    assert set(params['fields'].split(','))==set(LABELS)
    assert params['resource_id']==DATASET and params['offset']==0 and params['limit']==2
    assert json.loads(params['filters'])=={
        'uen':'202612345A','entity_type_description':'Local Company','entity_status_description':'Live Company'}
    assert 'q' not in params and 'sort' not in params
    with pytest.raises(ValueError,match='One exact identity'):
        a.identity_parameters(schema,uen='202612345A',legal_name='SYNTHETIC CONCRETE PTE. LTD.')
    with pytest.raises(ValueError,match='Invalid UEN'):
        a.identity_parameters(schema,uen='BAD')


def test_identity_lookup_rejects_extra_fields_and_ambiguous_matches():
    schema=parse_metadata(metadata(),DATASET)
    a=adapter()
    name='SYNTHETIC CONCRETE PTE. LTD.'
    allowed={key:row()[key] for key in LABELS}
    assert json.loads(a.identity_parameters(schema,legal_name=name)['filters'])['entity_name']==name
    records,stats=a.parse_identity_page(page([allowed]),schema,legal_name=name,observed_at=NOW)
    assert [item.registration_number for item in records]==['202612345A'] and not stats['has_more']
    with pytest.raises(ACRAError,match='filter_unverified'):
        a.parse_identity_page(page([allowed]),schema,legal_name=name.lower(),observed_at=NOW)
    with pytest.raises(ACRAError,match='schema_changed'):
        a.parse_identity_page(page([row()]),schema,legal_name=name,observed_at=NOW)
    with pytest.raises(ACRAError,match='identity_ambiguous'):
        a.parse_identity_page(page([allowed],total=2),schema,legal_name=name,observed_at=NOW)

def test_discovery_reads_documented_collection_wrapper():
    data={'code':0,'data':{'collectionMetadata':{'collectionId':'2','childDatasets':[DATASET]},
        'datasetMetadata':[metadata()['data']]},'errorMsg':''}
    discovered=parse_discovery(data)
    assert discovered[0].dataset_id==DATASET and discovered[0].shard=='C'

class Response:
    def __init__(self,status=200,payload=None):self.status_code=status;self.payload=payload or metadata();self.closed=False
    def iter_content(self,chunk_size):yield json.dumps(self.payload).encode()
    def close(self):self.closed=True

class Wire:
    def __init__(self,responses):self.responses=iter(responses);self.calls=[]
    def request(self,*args,**kwargs):self.calls.append((args,kwargs));return next(self.responses)

def test_no_authorization_no_http_even_for_metadata():
    w=Wire([Response()]);client=BoundedClient(load_acra('config'),reserve=None,finish=None,session=w)
    with pytest.raises(ACRAError,match='authorization_required'):client.get('metadata',DATASET)
    assert w.calls==[]

def test_http_429_fixed_safe_error_no_retry_and_no_credentials_in_error():
    w=Wire([Response(429,{'errorMsg':'SECRET RAW BODY'})]);events=[]
    client=BoundedClient(load_acra('config'),reserve=lambda *a:len(events),finish=lambda *a:events.append(a),session=w,credential='SECRET',sleeper=lambda _:None)
    with pytest.raises(ACRAError,match='api_quota') as e:client.get('metadata',DATASET)
    assert len(w.calls)==1 and 'SECRET' not in str(e.value) and events[0][1]=='api_quota'
    assert w.calls[0][1]['headers']['x-api-key']=='SECRET'

def test_bounded_client_counts_metadata_against_limit():
    w=Wire([Response(),Response(),Response(),Response()]);client=BoundedClient(load_acra('config'),reserve=lambda *a:1,finish=lambda *a:None,session=w,sleeper=lambda _:None)
    for _ in range(3):client.get('metadata',DATASET)
    with pytest.raises(ACRAError,match='request_limit'):client.get('metadata',DATASET)
    assert len(w.calls)==3


def test_rate_spacing_cannot_start_request_past_duration_limit(monkeypatch):
    import verdantrock_leads.b2b_sources.acra.transport as transport
    clock=[0.0];monkeypatch.setattr(transport.time,'monotonic',lambda:clock[0])
    w=Wire([Response()]);reservations=[]
    def sleep(seconds):clock[0]+=seconds
    client=BoundedClient(load_acra('config'),reserve=lambda *a:reservations.append(a),
        finish=lambda *a:None,session=w,sleeper=sleep)
    clock[0]=89.0;client.last_attempt=88.5
    with pytest.raises(ACRAError,match='time_limit'):client.get('metadata',DATASET)
    assert w.calls==[] and reservations==[] and client.requests==0
