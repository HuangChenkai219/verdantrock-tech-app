"""Protocol tests use an explicitly synthetic package and dedicated ODbL target."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from hashlib import sha256
import json,sqlite3
import pytest

ROOT=Path(__file__).resolve().parents[1]


def setup(tmp_path):
    from verdantrock_leads.lead_collection.osm_package import OsmPackage,trial_scope,OsmPackagePolicy
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    now=datetime.now(timezone.utc);scope=trial_scope(ROOT/'config');w,s,e,n=scope['bbox']
    raw=dict(synthetic=True,osm3s=dict(timestamp_osm_base=(now-timedelta(minutes=1)).isoformat()),elements=[dict(type='node',id=900000001,version=1,timestamp=(now-timedelta(days=1)).isoformat(),lat=(s+n)/2,lon=(w+e)/2,tags={'name':'SYNTHETIC D10 TEST ONLY','industrial':'concrete_plant','phone':'must not retain'},uid=123,user='must not retain')])
    path=tmp_path/'osm-package.json';path.write_text(json.dumps(raw),encoding='utf-8');digest=sha256(path.read_bytes()).hexdigest()
    policy=OsmPackagePolicy(package_sha256=digest,source_kind='synthetic_test',country_code='SG',region='sg_west_tile8',bbox=scope['bbox'],
        boundary_sha256=scope['boundary_sha256'],review_reference='D10 protocol-only synthetic fixture, not real source permission',
        valid_from=now-timedelta(minutes=1),valid_until=now+timedelta(minutes=30),api_review='permitted',geometry='permitted',association='denied',
        grant=dict(provider_id='osm',product_id='osm_test_protocol',dataset_id=digest,contract_reference='SYNTHETIC TEST ONLY, NO REAL RIGHTS ISSUED',license_url='https://www.openstreetmap.org/copyright',countries=['SG'],identity_kinds=['place'],fields=['company_name','address','industry_category'],commercial_internal='permitted',retention='permitted',crm_storage='denied',csv_export='denied',b2b_prospecting='denied',reviewer='isolated fixture',reviewed_at=now-timedelta(minutes=2),expires_at=now+timedelta(days=1)))
    (tmp_path/'osm-policy.json').write_text(policy.model_dump_json(),encoding='utf-8')
    package=OsmPackage(tmp_path,config_dir=ROOT/'config');db=tmp_path/'osm_leads.sqlite3';ODbLStore(db)
    OsmIngress.initialize(db,package,storage_profile='synthetic_test')
    return package,OsmIngress(db,package),raw


def test_package_retains_identity_drops_private_fields_and_never_claims_real(tmp_path):
    package,_,raw=setup(tmp_path);batch=package.batch()
    assert batch.synthetic and len(batch.records)==1 and batch.network_requests==0
    r=batch.records[0];assert r.source_record_id=='node/900000001' and r.source_version=='1'
    assert r.retained_place.metadata['synthetic'] is True
    assert r.retained_place.phone is None and 'phone' not in r.retained_place.metadata['tags']
    assert 'user' not in r.retained_place.metadata and r.observed_at


def test_atomic_odbl_receipt_duplicates_reopen_and_rollback(tmp_path):
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    package,store,_=setup(tmp_path);batch=package.batch()
    receipt=store.persist(batch,execution_id='first',plan_id='p',actor='test',countries=['SG'])
    assert receipt['committed'] and not receipt['business_ingested'] and receipt['synthetic']
    assert receipt['counts']['created']==1
    assert store.persist(batch,execution_id='first',plan_id='p',actor='test',countries=['SG'])==receipt
    again=store.persist(batch,execution_id='second',plan_id='p',actor='test',countries=['SG'])
    assert again['counts']['duplicate']==1 and again['counts']['created']==0
    assert OsmIngress(store.database,package).receipt('osm','first')==receipt
    with pytest.raises(RuntimeError):store.persist(batch,execution_id='failed',plan_id='p',actor='test',countries=['SG'],failpoint=lambda stage:(_ for _ in ()).throw(RuntimeError('interrupt')))
    assert store.receipt('osm','failed') is None
    with sqlite3.connect(store.database) as c:assert c.execute('SELECT count(*) FROM osm_records').fetchone()[0]==1


def test_origin_rights_country_hash_and_scope_fail_closed(tmp_path):
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    package,store,raw=setup(tmp_path)
    with pytest.raises(ValueError,match='synthetic'):OsmIngress.initialize(tmp_path/'other.sqlite3',package,storage_profile='isolated_odbl_business')
    with pytest.raises(ValueError,match='country'):store.persist(package.batch(),execution_id='bad',plan_id='p',actor='test',countries=['MY'])
    path=tmp_path/'osm-package.json';path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='hash'):package.batch()


def test_scope_has_verified_country_polygon_and_small_area():
    from verdantrock_leads.lead_collection.osm_package import trial_scope
    scope=trial_scope(ROOT/'config');w,s,e,n=scope['bbox']
    assert scope['country_code']=='SG' and (e-w)*(n-s)<0.001
    assert len(scope['boundary_sha256'])==64 and scope['geometry_verified'] is True


def rewrite(package,raw,**policy_changes):
    from verdantrock_leads.lead_collection.osm_package import OsmPackage
    path=package.root/'osm-package.json';path.write_text(json.dumps(raw),encoding='utf-8');digest=sha256(path.read_bytes()).hexdigest()
    value=package.policy.model_dump(mode='json');value.update(policy_changes);value['package_sha256']=digest;value['grant']['dataset_id']=digest
    (package.root/'osm-policy.json').write_text(json.dumps(value),encoding='utf-8')
    return OsmPackage(package.root,config_dir=ROOT/'config')


@pytest.mark.parametrize('change',['country','coordinates','missing_version','private_real_origin','expiry','same_id_conflict'])
def test_package_rejects_invalid_scope_origin_and_versions(tmp_path,change):
    package,_,raw=setup(tmp_path)
    if change=='country':raw['elements'][0]['tags']['addr:country']='MY'
    if change=='coordinates':raw['elements'][0]['lat']=3.1
    if change=='missing_version':raw['elements'][0].pop('version')
    if change=='private_real_origin':raw['synthetic']=False
    if change=='same_id_conflict':raw['elements'].append(dict(raw['elements'][0],version=2))
    changes={}
    if change=='expiry':
        now=datetime.now(timezone.utc);changes=dict(valid_from=(now-timedelta(hours=2)).isoformat(),valid_until=(now-timedelta(hours=1)).isoformat())
    package=rewrite(package,raw,**changes)
    with pytest.raises(ValueError):package.batch()


def test_projection_discards_mapper_identity_and_never_creates_permission(tmp_path):
    from verdantrock_leads.lead_collection.osm_package import project_wire
    _,_,raw=setup(tmp_path);wire=json.dumps(raw).encode();projected=json.loads(project_wire(wire))
    assert projected['capture']['wire_sha256']==sha256(wire).hexdigest()
    assert 'uid' not in projected['elements'][0] and 'user' not in projected['elements'][0]
    assert 'phone' not in projected['elements'][0]['tags']
    # Projection is pure; it neither signs a grant nor silently relabels a fixture.
    assert 'osm-policy.json' not in projected and projected.get('synthetic') is True


def test_unlicensed_fields_removed_from_stored_tags(tmp_path):
    package,_,raw=setup(tmp_path);value=package.policy.model_dump(mode='json')
    value['grant']['fields']=['industry_category'];(tmp_path/'osm-policy.json').write_text(json.dumps(value),encoding='utf-8')
    from verdantrock_leads.lead_collection.osm_package import OsmPackage
    row=OsmPackage(tmp_path,config_dir=ROOT/'config').batch().records[0]
    assert 'company_name' not in row.fields and row.retained_place.company_name is None
    assert 'name' not in row.retained_place.metadata['tags']


def test_version_history_and_receipt_survive_permission_withdrawal(tmp_path):
    from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
    package,store,raw=setup(tmp_path)
    first=store.persist(package.batch(),execution_id='v1',plan_id='p',actor='test',countries=['SG'])
    raw['elements'][0]['version']=2;raw['elements'][0]['tags']['name']='SYNTHETIC SECOND OBSERVATION'
    package=rewrite(package,raw);store=OsmIngress(store.database,package)
    second=store.persist(package.batch(),execution_id='v2',plan_id='p',actor='test',countries=['SG'])
    assert second['counts']['updated']==1
    with sqlite3.connect(store.database) as con:
        content=json.loads(con.execute('SELECT content_json FROM osm_records').fetchone()[0])
        assert content['source_version']=='2' and content['metadata']['observation_history'][0]['content']['source_version']=='1'
        assert con.execute('SELECT count(*) FROM osm_ingress_policies').fetchone()[0]==2
        assert all(json.loads(v[0])['source_kind']=='synthetic_test' for v in con.execute('SELECT policy_json FROM osm_ingress_policies'))
    (tmp_path/'osm-policy.json').rename(tmp_path/'withdrawn-policy.json')
    assert OsmIngress.read_receipt(store.database,'v1')==first
    with pytest.raises(ValueError):store.persist(package.batch(),execution_id='closed',plan_id='p',actor='test',countries=['SG'])


def test_synthetic_package_has_no_employee_query_or_filter_signal(tmp_path):
    from verdantrock_leads.lead_collection.bridges import MapBridge
    package,store,_=setup(tmp_path)
    store.persist(package.batch(),execution_id='test',plan_id='p',actor='test',countries=['SG'])
    rows,partial=MapBridge(store.database,config_dir=ROOT/'config').records()
    assert rows==[] and partial is False
