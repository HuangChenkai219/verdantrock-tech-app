"""Exercise SG review contracts only in pytest fixture directories."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from verdantrock_leads.lead_collection.bridges import MapBridge
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.lead_collection.osm_ingress import OsmIngress
from verdantrock_leads.lead_collection.osm_package import (
    OsmPackage, OsmPackagePolicy, SG_PBF_REVIEW_DIRECTORY, singapore_pbf_review_scope,
)
from verdantrock_leads.multi_source.odbl_store import ODbLStore

ROOT=Path(__file__).resolve().parents[1]


def make_package(directory,offsets,now,*,legacy=False):
    scope=singapore_pbf_review_scope(ROOT/'config')
    w,s,e,n=scope['bbox']
    from verdantrock_leads.search_planning.catalog import load_catalog
    from verdantrock_leads.search_planning.geography import load_boundary

    boundary=load_boundary(load_catalog(ROOT/'config').area('5fc98424-0388-5a16-bba1-2b5dc04e5fb5')).geometry
    position=boundary.representative_point()
    source_url='https://download.bbbike.org/osm/bbbike/Singapore/Singapore.osm.pbf'
    capture=dict(projection='d13.pbf.v1',file_sha256='a'*64,file_bytes=41000000,
        source_url=source_url,extract_version='fixture',downloaded_at=now.isoformat(),
        license='ODbL-1.0',attribution='© OpenStreetMap contributors',selection='industry_sample',
        incomplete=False,coordinate_kind='in_scope_geometry_representative_point',
        provenance='reviewer_declared_hash_checked')
    elements=[dict(type='node',id=90000001+i,version=1,timestamp=datetime(2024,1,1,tzinfo=timezone.utc).isoformat(),
        lat=position.y,lon=position.x,tags={'name':f'ISOLATED FIXTURE {i}','industrial':'concrete_plant'})
        for i in offsets]
    raw=json.dumps(dict(synthetic=False,osm3s=dict(timestamp_osm_base=now.isoformat()),capture=capture,
        elements=elements)).encode()
    digest=sha256(raw).hexdigest()
    p=OsmPackagePolicy(package_sha256=digest,source_kind='real_provider',country_code='SG',
        region=scope['region'],bbox=(w,s,e,n),boundary_sha256=scope['boundary_sha256'],
        review_reference='pytest isolated real-envelope fixture, no actual source authority',
        valid_from=now-timedelta(minutes=1),valid_until=now+timedelta(minutes=20),api_review='permitted',
        geometry='permitted',association='permitted',business_evidence='permitted',
        grant=dict(provider_id='osm',product_id='osm_objects',dataset_id=digest,contract_reference='TEST ONLY',
            license_url='https://www.openstreetmap.org/copyright',countries=['SG'],identity_kinds=['place'],
            fields=['company_name','address','industry_category'],commercial_internal='permitted',
            b2b_prospecting='permitted',retention='permitted',crm_storage='denied',csv_export='denied',
            reviewer='isolated fixture',reviewed_at=now,expires_at=now+timedelta(days=30)))
    edition=directory if legacy else directory/SG_PBF_REVIEW_DIRECTORY/fingerprint(p.model_dump(mode='json'))
    edition.mkdir(parents=True,exist_ok=True)
    (edition/'osm-package.json').write_bytes(raw)
    (edition/'osm-policy.json').write_text(p.model_dump_json(),encoding='utf-8')
    return OsmPackage(edition,config_dir=ROOT/'config')


def persist(store,key):
    return store.persist(store.package.batch(),execution_id=key,plan_id=key,actor='isolated fixture',countries=['SG'])


def test_refresh_preserves_prior_receipt_and_keeps_other_active_policy_readable(tmp_path):
    now=datetime.now(timezone.utc)
    first=make_package(tmp_path,[0,1],now-timedelta(seconds=10),legacy=True)
    database=tmp_path/'osm_leads.sqlite3'
    ODbLStore(database)
    store=OsmIngress.initialize(database,first,storage_profile='isolated_odbl_business')
    original=persist(store,'original')
    bridge=MapBridge(database,config_dir=ROOT/'config')
    assert len(bridge.records()[0])==2

    second=make_package(tmp_path,range(1,51),now)
    receipt=persist(OsmIngress(database,second),'continued')
    assert receipt['counts']['created']==49
    assert receipt['counts']['refreshed']==1
    assert OsmIngress.read_receipt(database,'original')==original
    (second.root/'osm-package.json').unlink()
    rows=bridge.records()[0]
    assert len(rows)==51
    views=[bridge.view(*row) for row in rows]
    assert all('map_api:association' in view.permitted_destinations for view in views)
    assert sum(view.persistence['policy_hash']==first.policy_hash for view in views)==1
    assert sum(view.persistence['policy_hash']==second.policy_hash for view in views)==50

    (second.root/'osm-policy.json').unlink()
    assert len(bridge.records()[0])==1
    assert OsmIngress.read_receipt(database,'continued')==receipt


def test_sg_projected_package_requires_exact_ceiling(tmp_path):
    package=make_package(tmp_path,range(51),datetime.now(timezone.utc))
    with pytest.raises(ValueError,match='record_limit'):
        package.batch()


def test_native_owner_pending_digest_controls_repeat_import(tmp_path,monkeypatch):
    import sys
    monkeypatch.syspath_prepend(str(ROOT/'scripts'))
    import dev_sg_osm_review as native

    now=datetime.now(timezone.utc)
    legacy=make_package(tmp_path,[0],now-timedelta(seconds=10),legacy=True)
    database=tmp_path/'osm_leads.sqlite3'
    ODbLStore(database)
    original=OsmIngress.initialize(database,legacy,storage_profile='isolated_odbl_business')
    persist(original,'original')
    replacement=make_package(tmp_path,range(1,22),now-timedelta(seconds=5))
    raw=(replacement.root/'osm-package.json').read_bytes()
    mock_owner=SimpleNamespace(require_existing=lambda _: {'id':'fixture-only'})
    listener=(1,0,'DEV_LOCAL_NORMAL')
    connection={'port':12345}
    monkeypatch.setattr(native,'DevLocalOwner',lambda _:mock_owner)
    monkeypatch.setattr(native,'_bundle',lambda:(raw,replacement.policy.package_sha256,21))
    monkeypatch.setattr(native,'safe_listener',lambda _:listener)
    monkeypatch.setattr(native,'validate_local',lambda _:connection)
    monkeypatch.setattr(native,'get_local_api',lambda *_:{'data':{'startup_profile':'DEV_LOCAL_NORMAL'}})
    call=lambda action,operation,decision: native.native_review(tmp_path,connection,action,operation,lambda *_:decision)
    assert call('status',None,0)=={'state':'ready','records':21}
    assert call('commit','no',7)['state']=='cancelled'
    assert OsmIngress.read_receipt(database,'no') is None
    assert call('commit','yes',6)=={'state':'committed','records':21}
    assert call('status',None,0)=={'state':'already_installed','records':21}
    assert call('commit','again',6)['state']=='already_installed'
    assert OsmIngress.read_receipt(database,'again') is None
    bridge=MapBridge(database,config_dir=ROOT/'config')
    assert len(bridge.records()[0])==22
