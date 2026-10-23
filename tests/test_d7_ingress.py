"""No external data. Explicit test namespace, actual SQLite commits and reopens."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sqlite3
from uuid import uuid4

import pytest


def setup_store(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import TestIngress
    from verdantrock_leads.b2b_sources.models import RightsGrant
    for name in ('leads.sqlite3','osm_leads.sqlite3'):
        with sqlite3.connect(tmp_path/name) as c:c.execute('CREATE TABLE historical(value TEXT)')
    now=datetime.now(timezone.utc)
    grants={p:RightsGrant(provider_id=p,product_id='synthetic-source-review',dataset_id='fixture-v1',
        contract_reference='Synthetic first party test storage only, NOT real source permission',
        license_url='https://synthetic.invalid/test-license',countries=['SG'],identity_kinds=['place'],
        fields=['company_name','address','industry_category'],commercial_internal='permitted',retention='permitted',
        crm_storage='denied',csv_export='denied',b2b_prospecting='denied',reviewer='isolated test owner',
        reviewed_at=now-timedelta(seconds=1),expires_at=now+timedelta(days=1)) for p in ('osm','overture')}
    TestIngress.initialize(tmp_path,grants,geometry_storage=True)
    return TestIngress(tmp_path),grants


def batch(provider='overture',ids=('one',),legal=None):
    from verdantrock_leads.lead_collection.provider_protocol import ProviderBatch,ProviderRecord,SourceRights
    rows=[ProviderRecord(id=str(uuid4()),provider=provider,source_record_id=i,source_version='fixture-v1',
        observed_at=datetime.now(timezone.utc),country_code='SG',region='sg_west_tile8',industry='concrete',kind='map_place',
        fields={'company_name':'SYNTHETIC CONCRETE '+i,'address':'Same address'},geometry={'type':'Point','coordinates':[103.7,1.3]},
        source_url='https://synthetic.invalid/'+i,rights=SourceRights(source_license='synthetic',license_url='https://synthetic.invalid/test-license',
        attribution='Synthetic test only',storage_partition='odbl' if provider=='osm' else 'overture'),
        legal_identity=legal) for i in ids]
    return ProviderBatch(query_id=uuid4(),provider=provider,fixture_id='test',records=rows,scanned=len(rows),duplicates=0,rejected=0,bytes_read=50,strategy='osm_elements')


def submit(store,b,run='run-one',**kwargs):
    return store.persist(b,execution_id=run,plan_id='plan-one',actor='worker-fixture',countries=['SG'],**kwargs)


def test_persistent_receipt_duplicate_and_partition(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import TestIngress
    store,_=setup_store(tmp_path);b=batch();a=submit(store,b)
    assert a['committed'] and a['storage_scope']=='synthetic_test' and not a['business_ingested']
    assert a['counts']['imported']==1 and len(a['lead_ids'])==1
    assert TestIngress(tmp_path).receipt(b.provider,'run-one')==a
    assert submit(store,b)==a
    again=submit(store,b,'run-two')
    assert again['counts']['duplicate']==1 and again['lead_ids']==a['lead_ids']
    osm=batch('osm');submit(store,osm,'osm-one')
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:assert c.execute("SELECT count(*) FROM test_ingress_observations WHERE provider='osm'").fetchone()[0]==0
    with sqlite3.connect(tmp_path/'osm_leads.sqlite3') as c:assert c.execute('SELECT count(*) FROM test_ingress_observations').fetchone()[0]==1


def test_distinct_lawyers_shared_address_and_same_entity_multiple_places(tmp_path):
    store,_=setup_store(tmp_path)
    b=batch(ids=('a','b'));a=submit(store,b)
    views=store.views();assert len({r.entity_id for r in views})==2
    legal={'jurisdiction':'SG-TEST','number':'test-legal-1','corroboration':'synthetic independent fixture'}
    c=batch(ids=('c','d'),legal=legal);submit(store,c,'second')
    rows=[r for r in store.views() if r.source_record_id in {'c','d'}]
    assert rows[0].entity_id==rows[1].entity_id and rows[0].persistence['location_id']!=rows[1].persistence['location_id']
    assert len(a['lead_ids'])==2


def test_reject_rights_country_tamper_and_atomic_rollback(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import IngressError
    store,_=setup_store(tmp_path);b=batch(ids=('a','b'))
    with pytest.raises(IngressError,match='country'):store.persist(b,execution_id='r',plan_id='p',actor='w',countries=['MY'])
    with pytest.raises(RuntimeError,match='failure'):
        submit(store,b,failpoint=lambda stage: (_ for _ in ()).throw(RuntimeError('failure')) if stage=='after_record' else None)
    assert store.views()==[] and store.receipt('overture','run-one') is None
    submit(store,b)
    changed=b.model_copy(deep=True);changed.records[0].fields['company_name']='altered'
    with pytest.raises(IngressError,match='batch_conflict'):submit(store,changed)
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        grant=json.loads(c.execute("SELECT grant_json FROM test_ingress_grants WHERE provider='overture'").fetchone()[0]);grant['retention']='denied'
        c.execute("UPDATE test_ingress_grants SET grant_json=? WHERE provider='overture'",(json.dumps(grant),))
    with pytest.raises(IngressError,match='rights'):submit(store,b,'new-run')
    assert all(not r.fields for r in store.views())


def test_unknown_intent_never_blind_resubmits(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import IngressError
    store,_=setup_store(tmp_path);b=batch()
    assert store.receipt('overture','missing') is None
    # Intent exists but target has no receipt: this must be an explicit block.
    with pytest.raises(IngressError,match='reconciliation_required'):
        submit(store,b,resuming_intent=True)
    assert store.views()==[]


def test_init_refuses_existing_or_unsupported_schema(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import TestIngress,IngressError
    store,grants=setup_store(tmp_path)
    with pytest.raises(IngressError,match='already_initialized'):TestIngress.initialize(tmp_path,grants)
    with sqlite3.connect(tmp_path/'osm_leads.sqlite3') as c:c.execute('UPDATE test_ingress_meta SET version=999')
    with pytest.raises(IngressError,match='schema'):TestIngress(tmp_path)


def test_api_projection_keeps_odbl_and_test_export_boundaries(tmp_path):
    from verdantrock_leads.api.app import _lead
    store,_=setup_store(tmp_path);submit(store,batch());submit(store,batch('osm'),'osm')
    views={r.provider:_lead(r) for r in store.views()}
    assert views['overture'].fields['company_name'].startswith('SYNTHETIC')
    assert views['overture'].storage_scope=='synthetic_test' and views['overture'].persistence['committed']
    assert views['osm'].fields=={} and views['osm'].geometry is None
    assert views['osm'].storage_scope=='synthetic_test'


def test_expired_missing_field_and_cross_source_refused(tmp_path):
    from verdantrock_leads.lead_collection.test_ingress import IngressError
    store,_=setup_store(tmp_path);b=batch()
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        raw=c.execute('SELECT grant_json FROM test_ingress_grants').fetchone()[0];grant=json.loads(raw)
        grant['fields']=['company_name'];c.execute('UPDATE test_ingress_grants SET grant_json=?',(json.dumps(grant),))
    with pytest.raises(IngressError,match='field_rights'):submit(store,b)
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        grant=json.loads(raw);grant['expires_at']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        c.execute('UPDATE test_ingress_grants SET grant_json=?',(json.dumps(grant),))
    with pytest.raises(IngressError,match='rights'):submit(store,b)
    b.records[0].provider='osm'
    with pytest.raises(IngressError,match='provider'):submit(store,b)
    assert store.views()==[]


def test_concurrent_original_operation_has_one_receipt(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    store,_=setup_store(tmp_path);b=batch()
    with ThreadPoolExecutor(max_workers=2) as pool:
        values=list(pool.map(lambda _:submit(store,b),range(2)))
    assert values[0]==values[1]
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        assert c.execute('SELECT count(*) FROM test_ingress_receipts').fetchone()[0]==1
        assert c.execute('SELECT count(*) FROM test_ingress_audit').fetchone()[0]==1


def test_new_source_version_preserves_observation_history(tmp_path):
    store,_=setup_store(tmp_path);b=batch();first=submit(store,b)
    changed=b.model_copy(deep=True);changed.records[0].source_version='fixture-v2'
    changed.records[0].fields['company_name']='SYNTHETIC SECOND VERSION'
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        grant=json.loads(c.execute('SELECT grant_json FROM test_ingress_grants').fetchone()[0]);grant['dataset_id']='fixture-v2'
        c.execute('UPDATE test_ingress_grants SET grant_json=?',(json.dumps(grant),))
    second=submit(store,changed,'second-version')
    assert first['lead_ids']==second['lead_ids']
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        assert c.execute('SELECT count(*) FROM test_ingress_observations').fetchone()[0]==2
        assert c.execute('SELECT count(*) FROM test_ingress_entities').fetchone()[0]==1
    assert store.views()[0].fields['company_name']=='SYNTHETIC SECOND VERSION'


def test_failed_schema_migration_rolls_back_existing_tables(tmp_path,monkeypatch):
    from verdantrock_leads.lead_collection import test_ingress as module
    from verdantrock_leads.b2b_sources.models import RightsGrant
    store,grants=setup_store(tmp_path)
    # Separate new target so prior successful migration stays untouched.
    target=tmp_path/'new';target.mkdir()
    for name in ('leads.sqlite3','osm_leads.sqlite3'):
        with sqlite3.connect(target/name) as c:c.execute('CREATE TABLE historical(value TEXT)');c.execute("INSERT INTO historical VALUES('preserved')")
    monkeypatch.setattr(module,'SCHEMA',[*module.SCHEMA[:2],'NOT SQL'])
    with pytest.raises(sqlite3.DatabaseError):module.TestIngress.initialize(target,grants)
    for name in ('leads.sqlite3','osm_leads.sqlite3'):
        with sqlite3.connect(target/name) as c:
            assert c.execute('SELECT value FROM historical').fetchone()[0]=='preserved'
            assert not c.execute("SELECT name FROM sqlite_master WHERE name LIKE 'test_ingress_%'").fetchall()


def test_revoked_industry_field_and_geometry_are_not_projected(tmp_path):
    from verdantrock_leads.api.app import _lead
    from verdantrock_leads.lead_collection.test_ingress import IngressError
    store,_=setup_store(tmp_path);submit(store,batch())
    with sqlite3.connect(tmp_path/'leads.sqlite3') as c:
        grant=json.loads(c.execute('SELECT grant_json FROM test_ingress_grants').fetchone()[0]);grant['fields']=['company_name']
        c.execute('UPDATE test_ingress_grants SET grant_json=?,geometry_storage=0',(json.dumps(grant),))
    view=_lead(store.views()[0]);assert view.industries==[] and view.geometry is None
    assert 'geometry' not in view.allowed_fields and 'industry' not in view.allowed_fields
    with pytest.raises(IngressError,match='geometry_storage_rights'):submit(store,batch(),'geometry-denied')


def test_http_query_cannot_search_hidden_odbl_fields(tmp_path,monkeypatch):
    from verdantrock_leads.api.app import _lead
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery,LeadView
    store,_=setup_store(tmp_path)
    app=LeadCollectionService(tmp_path/'leads.sqlite3',tmp_path/'osm_leads.sqlite3')
    row=LeadView(id='hidden',kind='map_place',provider='osm',source_record_id='secret-id',country_code='SG',
        fields={'company_name':'SECRET TEST COMPANY'},review_status='pending',confirmations={},attribution='ODbL',permitted_destinations=['odbl_review_only'])
    monkeypatch.setattr(app,'_views',lambda *args:([row],False))
    assert app.query(LeadQuery(provider='osm',text='SECRET'),projection=_lead).items==[]


def test_cross_provider_identifier_never_merges_odbl_partition(tmp_path):
    store,_=setup_store(tmp_path)
    legal={'jurisdiction':'SG-TEST','number':'same-test-id','corroboration':'Synthetic independent test assertion'}
    submit(store,batch('overture',legal=legal),'overture-original')
    submit(store,batch('osm',legal=legal),'osm-original')
    rows=store.views()
    assert len({r.entity_id for r in rows})==2
    assert {r.persistence['partition'] for r in rows}=={'odbl','overture'}
    assert all(len(r.persistence['execution_ids'])==1 for r in rows)
