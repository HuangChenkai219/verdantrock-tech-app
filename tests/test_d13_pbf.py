from datetime import datetime,timezone,timedelta
from hashlib import sha256
import json
import pytest
from test_d10_osm import setup,rewrite


def pbf(tmp_path):
    import osmium
    from verdantrock_leads.lead_collection.osm_package import trial_scope
    scope=trial_scope();w,s,e,n=scope['bbox'];x=(w+e)/2;y=(s+n)/2
    path=tmp_path/'synthetic-sg.osm.pbf';now=datetime.now(timezone.utc)-timedelta(days=1)
    with osmium.SimpleWriter(str(path)) as f:
        for i,coords in enumerate([(x,y),(x+.0001,y),(x+.0001,y+.0001),(x,y+.0001)],1):
            f.add_node(osmium.osm.mutable.Node(id=i,location=coords,version=2,timestamp=now,
                tags={'name':'SYNTHETIC SG PBF TEST','industrial':'concrete_plant','phone':'excluded'} if i==1 else {}))
        f.add_way(osmium.osm.mutable.Way(id=10,nodes=[1,2,3,4,1],version=3,timestamp=now,tags={'man_made':'works','product':'cement'}))
        f.add_relation(osmium.osm.mutable.Relation(id=20,members=[('w',10,'outer')],version=4,timestamp=now,tags={'type':'multipolygon','man_made':'works','product':'precast_concrete'}))
    manifest=dict(source_url='https://download.bbbike.org/osm/bbbike/Singapore/Singapore.osm.pbf',license='ODbL-1.0',
        attribution='© OpenStreetMap contributors; SYNTHETIC fixture',downloaded_at=datetime.now(timezone.utc),
        data_version='synthetic-pbf-test',sha256=sha256(path.read_bytes()).hexdigest(),country_codes=['SG'],synthetic=True)
    return path,manifest


def test_real_pbf_parser_to_existing_odbl_transaction(tmp_path):
    from verdantrock_leads.lead_collection.osm_pbf import project_pbf
    path,manifest=pbf(tmp_path);raw=json.loads(project_pbf(path,manifest))
    assert raw['capture']['projection']=='d13.pbf.v1' and 'wire_sha256' not in raw['capture']
    assert {r['type'] for r in raw['elements']}=={'node','way','relation'}
    assert all('phone' not in r['tags'] for r in raw['elements'])
    package,store,_=setup(tmp_path);package=rewrite(package,raw);store.package=package
    batch=package.batch();assert batch.synthetic and len(batch.records)==3
    assert all(r.retained_place.phone is None for r in batch.records)
    assert next(r for r in batch.records if r.source_record_id=='way/10').retained_place.metadata['coordinate_kind']=='in_scope_geometry_representative_point'
    receipt=store.persist(batch,execution_id='pbf-fixture',plan_id='p',actor='fixture',countries=['SG'])
    assert receipt['committed'] and receipt['counts']['created']==3 and not receipt['business_ingested']
    assert store.receipt('osm','pbf-fixture')==receipt


@pytest.mark.parametrize('case',['country','source','hash'])
def test_pbf_provenance_rejects_bad_inputs(tmp_path,case):
    from verdantrock_leads.lead_collection.osm_pbf import project_pbf
    path,manifest=pbf(tmp_path)
    if case=='country':manifest['country_codes']=['MY']
    if case=='source':manifest['source_url']='https://example.invalid/sg.osm.pbf'
    if case=='hash':manifest['sha256']='0'*64
    with pytest.raises(ValueError):project_pbf(path,manifest)


def test_larger_evidence_is_specific_to_published_singapore_asset(tmp_path):
    from verdantrock_leads.lead_collection.osm_pbf import project_pbf,validate_pbf_evidence
    from verdantrock_leads.multi_source.osm_local import LocalLimits
    path,manifest=pbf(tmp_path)
    content=json.loads(project_pbf(path,manifest))
    capture=content['capture']|{'file_bytes':40*1024*1024}
    base=datetime.fromisoformat(content['osm3s']['timestamp_osm_base'])
    validate_pbf_evidence(capture,base)
    with pytest.raises(ValueError,match='pbf_file_limit'):
        validate_pbf_evidence(capture|{'source_url':'https://extract.bbbike.org/example.osm.pbf'},base)
    with pytest.raises(ValueError):
        LocalLimits(max_file_mb=64)


def test_second_pbf_observation_is_duplicate_but_same_version_tag_conflict_is_denied(tmp_path):
    from verdantrock_leads.lead_collection.osm_pbf import project_pbf
    path,manifest=pbf(tmp_path);raw=json.loads(project_pbf(path,manifest))
    package,store,_=setup(tmp_path);package=rewrite(package,raw);store.package=package
    store.persist(package.batch(),execution_id='first-pbf',plan_id='p',actor='fixture',countries=['SG'])
    raw['capture']['file_sha256']='1'*64;raw['capture']['extract_version']='next-extract'
    now=datetime.now(timezone.utc).isoformat();raw['capture']['downloaded_at']=now;raw['osm3s']['timestamp_osm_base']=now
    package=rewrite(package,raw);store.package=package
    receipt=store.persist(package.batch(),execution_id='second-pbf',plan_id='p',actor='fixture',countries=['SG'])
    assert receipt['counts']['duplicate']==3 and receipt['counts']['created']==0
    assert store.receipt('osm','first-pbf')['committed']
    raw['elements'][0]['tags']['name']='SAME VERSION CONFLICT'
    package=rewrite(package,raw);store.package=package
    with pytest.raises(ValueError,match='same_version_content_conflict'):
        store.persist(package.batch(),execution_id='bad-same-version',plan_id='p',actor='fixture',countries=['SG'])
    assert store.receipt('osm','bad-same-version') is None
