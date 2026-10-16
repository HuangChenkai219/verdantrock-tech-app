"""Synthetic PBF fixtures only; never counted as real enterprise discovery."""
from datetime import datetime,timezone
import hashlib
from pathlib import Path
import pytest
osmium=pytest.importorskip('osmium',reason='Install .[test,osm-local] for native PBF tests')
from shapely.geometry import box
from verdantrock_leads.multi_source.types import SearchRequest


def fixture(tmp_path):
    path=tmp_path/'synthetic.osm.pbf'
    with osmium.SimpleWriter(str(path)) as writer:
        for identity,coords,tags in [(1,(101.65,3.1),{'name':'Fixture Concrete','man_made':'works','product':'concrete'}),
            (2,(101.66,3.1),{}),(3,(101.66,3.11),{}),(4,(101.65,3.11),{}),
            (5,(102,4),{'name':'Outside fixture','man_made':'works'})]:
            writer.add_node(osmium.osm.mutable.Node(id=identity,location=coords,tags=tags,version=2))
        writer.add_way(osmium.osm.mutable.Way(id=10,nodes=[1,2,3,4,1],tags={'man_made':'works','product':'cement','name':'Fixture Way'},version=3))
        writer.add_relation(osmium.osm.mutable.Relation(id=20,members=[('w',10,'outer')],
            tags={'type':'multipolygon','man_made':'works','product':'precast_concrete','name':'Fixture Relation'},version=4))
        writer.add_relation(osmium.osm.mutable.Relation(id=21,members=[('w',999,'outer')],
            tags={'type':'multipolygon','man_made':'works','name':'Unresolved fixture'},version=1))
    return path,{'source_url':'https://download.geofabrik.de/asia/malaysia-singapore-brunei.html',
        'license':'ODbL-1.0','attribution':'© OpenStreetMap contributors; synthetic fixture',
        'downloaded_at':datetime.now(timezone.utc).isoformat(),'data_version':'offline-fixture',
        'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'country_codes':['MY','SG'],'synthetic':True}


def request():return SearchRequest(country_code='MY',region='Kuala Lumpur',bbox=(101.6,3.0,101.8,3.2),queries=['configured tags'],max_records=100,max_pages=1)


def test_pbf_nodes_ways_relations_and_manifest_provenance(tmp_path):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    path,manifest=fixture(tmp_path)
    source=LocalOSMSource(None,{'path':str(path),'manifest':manifest})
    batch=source.search(request())
    ids={c.source_record_id for c in batch.candidates}
    assert {'node/1','way/10','relation/20'}<=ids
    assert 'node/5' not in ids and 'relation/21' not in ids
    by_id={c.source_record_id:c for c in batch.candidates}
    assert by_id['node/1'].metadata['coordinate_kind']=='node'
    assert by_id['way/10'].metadata['geometry_type'] in {'LineString','MultiPolygon'}
    assert by_id['relation/20'].metadata['geometry_type']=='MultiPolygon'
    assert all(c.metadata['extract_sha256']==manifest['sha256'] for c in batch.candidates)
    assert source.statistics['unresolved_geometry']>=1
    assert source.statistics['peak_rss_bytes']>0
    assert source.statistics['network_requests']==0
    assert not batch.exhaustive  # unresolved element prevents a coverage claim


@pytest.mark.parametrize('problem',['hash','license','size','format','country'])
def test_local_precheck_and_scope_fail_closed(tmp_path,problem):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource,preflight
    path,manifest=fixture(tmp_path)
    options={'path':str(path),'manifest':manifest}
    if problem=='hash':manifest['sha256']='0'*64
    if problem=='license':manifest['license']='unknown'
    if problem=='size':options['max_file_mb']=0.00001
    if problem=='format':path.write_bytes(b'invalid PBF');manifest['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    if problem=='country':manifest['country_codes']=['SG']
    with pytest.raises(ValueError):LocalOSMSource(None,options).search(request())


def test_primitive_cap_is_not_full_coverage(tmp_path):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    path,manifest=fixture(tmp_path)
    source=LocalOSMSource(None,{'path':str(path),'manifest':manifest,'max_scan_elements':2})
    batch=source.search(request())
    assert batch.truncated and not batch.exhaustive
    assert source.statistics['primitive_elements_scanned']<=2


def test_local_import_is_idempotent_and_keeps_entities_separate(tmp_path):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource,import_local
    from test_task5_planner import setup
    import sqlite3
    c,config,p=setup(tmp_path);path,manifest=fixture(tmp_path)
    boundary=box(*request().bbox)
    a=import_local(config,p,LocalOSMSource(None,{'path':str(path),'manifest':manifest}),request(),boundary,allow_synthetic=True)
    b=import_local(config,p,LocalOSMSource(None,{'path':str(path),'manifest':manifest}),request(),boundary,allow_synthetic=True)
    assert a['new_records']>=3 and b['new_records']==0
    assert b['duplicate_source_records']==a['new_records']
    assert sqlite3.connect(tmp_path/'formal.sqlite3').execute('SELECT count(*) FROM companies').fetchone()[0]==0
    assert b['backup'] and Path(b['backup']).is_file()


def test_synthetic_import_denied_without_test_only_opt_in(tmp_path):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource,import_local
    from test_task5_planner import setup
    c,config,p=setup(tmp_path);path,manifest=fixture(tmp_path)
    with pytest.raises(ValueError,match='synthetic'):
        import_local(config,p,LocalOSMSource(None,{'path':str(path),'manifest':manifest}),request(),box(*request().bbox))


def test_local_worker_deadline_and_rss_limits(tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    import psutil
    from types import SimpleNamespace
    path,manifest=fixture(tmp_path)
    with pytest.raises(ValueError,match='time_limit'):
        LocalOSMSource(options={'path':str(path),'manifest':manifest,'max_seconds':.001}).search(request())
    monkeypatch.setattr(psutil,'Process',lambda _:SimpleNamespace(memory_info=lambda:SimpleNamespace(rss=600*1024*1024)))
    with pytest.raises(ValueError,match='memory_limit'):
        LocalOSMSource(options={'path':str(path),'manifest':manifest}).search(request())


def test_local_administrative_geometry_filter_and_mutation_guard(tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    path,manifest=fixture(tmp_path)
    selected=box(101.7,3.0,101.8,3.2)  # synthetic geometry, not a real boundary
    source=LocalOSMSource(options={'path':str(path),'manifest':manifest,'boundary_wkt':selected.wkt})
    assert source.search(request()).returned==0
    assert source.statistics['administrative_geometry_filter_applied']
    import verdantrock_leads.multi_source.osm_local as module
    original=module._hash;calls=[]
    def change_hash(p):
        calls.append(p)
        return original(p) if len(calls)==1 else '0'*64
    monkeypatch.setattr(module,'_hash',change_hash)
    with pytest.raises(ValueError,match='hash_mismatch'):LocalOSMSource(options={'path':str(path),'manifest':manifest}).search(request())


def test_legacy_source_service_cannot_persist_synthetic_local_adapter(tmp_path):
    from verdantrock_leads.multi_source.osm_local import LocalOSMSource
    from verdantrock_leads.multi_source.service import search_source
    from test_task5_planner import setup
    import sqlite3
    c,config,p=setup(tmp_path);path,manifest=fixture(tmp_path)
    source=LocalOSMSource(options={'path':str(path),'manifest':manifest})
    from verdantrock_leads.geo import Boundary
    result=search_source(config,p,'osm',request(),adapter=source,boundary=Boundary(box(*request().bbox),'https://example.org','ODbL-1.0','fixture'))
    assert result['error_code']=='synthetic_import_denied'
    osm=Path(p.providers['osm'].options['database'])
    if osm.exists():
        with sqlite3.connect(osm) as con:assert con.execute('SELECT count(*) FROM osm_records').fetchone()[0]==0


def test_local_versions_never_regress_and_keep_prior_provenance(tmp_path):
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.multi_source.types import Candidate
    import json,sqlite3
    store=ODbLStore(tmp_path/'fixture.sqlite3')
    def c(version):return Candidate(source_provider='osm',source_record_id='node/42',source_version=str(version),
        country_code='MY',company_name=f'Fixture version {version}',source_license='ODbL-1.0',
        metadata={'extract_sha256':str(version),'object_version':version,'synthetic':True})
    assert store.save_local(c(3),{'score':30},'same-rule')
    assert not store.save_local(c(2),{'score':20},'same-rule')
    assert store.records()[0].source_version=='3'
    assert not store.save_local(c(4),{'score':40},'same-rule')
    current=store.records()[0]
    assert current.source_version=='4'
    history=current.metadata['observation_history']
    assert history[0]['content']['source_version']=='3'
    assert history[0]['content']['metadata']['extract_sha256']=='3'
    assert history[0]['assessments'][0]['assessment']['score']==30
    with sqlite3.connect(store.path) as con:
        assert json.loads(con.execute('SELECT assessment_json FROM osm_assessments').fetchone()[0])['score']==40
    assert not store.save_local(c(4),{'score':41},'same-rule')
    assert store.records()[0].metadata['observation_history']==history


def test_generic_local_service_preserves_newer_record_and_backs_up(tmp_path):
    from verdantrock_leads.multi_source.odbl_store import ODbLStore
    from verdantrock_leads.multi_source.types import Candidate,SearchBatch
    from verdantrock_leads.multi_source.service import search_source
    from verdantrock_leads.geo import Boundary
    from test_task5_planner import setup
    c,config,p=setup(tmp_path)
    store=ODbLStore(Path(p.providers['osm'].options['database']))
    old=Candidate(source_provider='osm',source_record_id='node/42',country_code='MY',source_version='3',
        company_name='Offline fixture',source_license='ODbL-1.0',latitude=3.1,longitude=101.65)
    store.save(old,{'score':30},'fixture-rule')
    class Adapter:
        mode='local';statistics={}
        def search(self,_):return SearchBatch(candidates=[old.model_copy(update={'source_version':'2'})],returned=1,scope='local_pbf_selected_tags_bbox')
    result=search_source(config,p,'osm',request(),adapter=Adapter(),boundary=Boundary(box(*request().bbox),'https://example.org','ODbL-1.0','fixture'))
    assert result['error_code'] is None and result['requests']==0
    assert store.records()[0].source_version=='3'
    assert len(result['local_mode_backups'])==2 and all(Path(x).exists() for x in result['local_mode_backups'])
