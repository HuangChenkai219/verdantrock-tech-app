"""Synthetic regional Parquet exercising the guarded local Places import."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
import struct

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from shapely.geometry import Point

from test_m1_3_overture import grant, stores
from test_m1_3_1_parquet import RangeSender
from test_m1_3_1_transport import http, setup
from verdantrock_leads.lead_collection.contracts import LeadQuery
from verdantrock_leads.lead_collection.errors import LeadError
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.sg_overture import (
    PlacesLimits, RegionalPlacesAsset, RegionalPlacesRangeScope, import_sg_controlled_ranges,
    import_sg_parquet, locate_sg_places_assets, singapore_boundary,
)


RELEASE = '2026-11-18.0'
REFERENCE = 'synthetic-regional-acceptance'


def place(key='test-place', *, x=103.76, y=1.35, country='SG', license_name='CDLA-Permissive-2.0',
          name='SYNTHETIC Ready Mix Concrete', category='concrete_manufacturer'):
    return dict(id=key, version=1, geometry=Point(x,y).wkb, operating_status='open',
        bbox=dict(xmin=x,xmax=x+1e-7,ymin=y,ymax=y+1e-7), names=dict(primary=name),
        addresses=[dict(country=country,freeform='SYNTHETIC PLACE ADDRESS')],
        sources=[dict(property='',dataset='synthetic',license=license_name)],
        basic_category=category,taxonomy=dict(primary=category,hierarchy=[category]),
        emails=['synthetic-private@example.invalid'])


def artifact(tmp_path, rows, **overrides):
    table = pa.Table.from_pylist(rows)
    geo = dict(version='1.1.0',primary_column='geometry',columns={'geometry':{'encoding':'WKB'}})
    file = tmp_path/'sg-places.parquet'
    pq.write_table(table.replace_schema_metadata({b'geo':json.dumps(geo).encode()}),file)
    values = dict(asset_id='synthetic',release=RELEASE,country_code='SG',region_bbox=(103.6,1.15,104.1,1.5),
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-0000.snappy.parquet',
        byte_size=file.stat().st_size,sha256=sha256(file.read_bytes()).hexdigest(),synthetic=True,
        source_authorization_reference=REFERENCE,received_at=datetime.now(timezone.utc))
    values.update(overrides)
    return file, RegionalPlacesAsset.model_validate(values)


def service(stores):
    permission = grant(source_version=RELEASE)
    permission.grant.dataset_id = RELEASE
    permission.grant.contract_reference = REFERENCE
    permission.grant.expires_at = datetime.now(timezone.utc) + timedelta(minutes=1)
    return LeadCollectionService(stores['database'], stores['osm_database'],
                                 allow_writes=True, overture_permission=permission)


def test_select_sg_industry_and_licensed_points_reuses_existing_transaction(stores, tmp_path):
    sample = place()
    file, asset = artifact(tmp_path, [
        sample, sample, place('offshore', x=103.8, y=1.20), place('foreign', country='MY'),
        place('mixed', license_name='Apache-2.0'), place('irrelevant', name='SYNTHETIC Cafe', category='restaurant'),
    ])
    app = service(stores)
    outcome = import_sg_parquet(app, file, asset)
    assert outcome['processed_records'] == 1 and outcome['network_requests'] == 0
    assert outcome['statistics']['duplicate_places'] == 1
    assert outcome['statistics']['rejections'] == {
        'outside_singapore': 1, 'country_not_confirmed': 1, 'license_not_admitted': 1, 'industry_not_matched': 1,
    }
    row, = app.query(LeadQuery(provider='overture')).items
    assert row.geometry['coordinates'] == [103.76,1.35]
    assert row.kind == 'map_place' and row.synthetic and 'email' not in row.fields
    assert row.field_evidence['geometry']['regional_artifact_sha256'] == asset.sha256
    assert import_sg_parquet(app,file,asset)['outcomes']['duplicate'] == 1


def test_rights_bound_to_exact_artifact_before_any_read(stores, tmp_path):
    _, asset = artifact(tmp_path, [place()], source_authorization_reference='wrong-reference-1')
    with pytest.raises(LeadError, match='rights_denied'):
        import_sg_parquet(service(stores), tmp_path/'absent.parquet', asset)


def test_hash_conflicts_and_resource_limits_leave_store_empty(stores, tmp_path):
    file, asset = artifact(tmp_path, [place(),place(name='SYNTHETIC Concrete Products')])
    app = service(stores)
    with pytest.raises(LeadError, match='source_version_changed'):
        import_sg_parquet(app,file,asset)
    with pytest.raises(LeadError, match='resource_limit'):
        import_sg_parquet(app,file,asset,limits=PlacesLimits(max_rows_examined=1))
    with pytest.raises(LeadError, match='invalid_input'):
        import_sg_parquet(app,file,asset.model_copy(update={'sha256':'a'*64}))
    assert not app.query(LeadQuery(provider='overture')).items


def test_stac_index_returns_only_places_fragment_overlapping_sg(tmp_path):
    file = tmp_path / 'index.parquet'
    url = (f'https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/release/{RELEASE}/'
           'theme=places/type=place/part-00012.zstd.parquet')
    overlap = dict(xmin=103., xmax=104., ymin=1., ymax=2.)
    distant = dict(xmin=100., xmax=101., ymin=1., ymax=2.)
    sample = dict(id='synthetic-fragment', collection='place', type='Feature', bbox=overlap,
                  num_rows=10, num_row_groups=2, assets={'aws':{'href':url,'file:size':1024}})
    pq.write_table(pa.Table.from_pylist([sample, {**sample, 'bbox':distant}, {**sample, 'collection':'building'}]), file)
    assert locate_sg_places_assets(file, RELEASE) == [
        dict(fragment='synthetic-fragment', url=url, byte_size=1024, bbox=overlap, rows=10, row_groups=2),
    ]
    with pytest.raises(LeadError, match='invalid_input'):
        locate_sg_places_assets(file, '2026-10-21.0')


def test_nested_ranges_prune_foreign_group_and_never_fetch_contact_pages(stores,tmp_path):
    candidates=[place(),place('foreign',x=101.,y=2.,country='MY')]
    for row in candidates:
        row['addresses'][0]['unapproved']='UNAPPROVED_NESTED_FIELD'
    table=pa.Table.from_pylist(candidates)
    geo={'version':'1.1.0','primary_column':'geometry','columns':{'geometry':{'encoding':'WKB'}}}
    output=io.BytesIO()
    pq.write_table(table.replace_schema_metadata({b'geo':json.dumps(geo).encode()}),output,row_group_size=1,
        write_statistics=['bbox.xmin','bbox.xmax','bbox.ymin','bbox.ymax'],compression='NONE')
    body=output.getvalue()
    campaign=setup(tmp_path)
    app=service(stores)
    scope=RegionalPlacesRangeScope(release=RELEASE,expected_size=len(body),etag='"fixture-etag"',
        official_url=f'https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-test.parquet',
        region_bbox=singapore_boundary(app.config_dir).bounds,source_authorization_reference=REFERENCE,
        received_at=datetime.now(timezone.utc),synthetic=True)
    length=struct.unpack('<I',body[-8:-4])[0]
    campaign.checkpoint('running',release=scope.release,assets=[scope.transport_asset],regional_scope_sha256=scope.scope_hash,
        footer_sha256={scope.official_url:sha256(body[-8-length:-8]).hexdigest()})
    sender=RangeSender(body)
    transport=http(campaign,sender)
    with pytest.raises(LeadError,match='rights_denied'):
        import_sg_controlled_ranges(app,transport,scope.model_copy(update={'etag':'"wrong"'}))
    assert sender.calls==[]
    result=import_sg_controlled_ranges(app,transport,scope)
    assert result['processed_records']==1 and result['statistics']['row_groups']==1
    assert result['statistics']['rows_examined']==1
    assert result['controlled_range_requests']==len(sender.calls)
    assert result['actual_network_entity_bytes']==0
    assert result['observed_entity_bytes']==sum(end-start+1 for start,end in sender.calls)<len(body)
    assert result['published_asset_bytes']==len(body) and result['projection_bytes']!=result['observed_entity_bytes']
    assert result['peak_sampled_rss_bytes']>=result['initial_rss_bytes'] and result['elapsed_seconds']>0
    metadata=pq.ParquetFile(io.BytesIO(body)).metadata
    excluded=[]
    for group_index in range(metadata.num_row_groups):
        group=metadata.row_group(group_index)
        for index in range(group.num_columns):
            column=group.column(index)
            if group_index==1 or column.path_in_schema in {'emails.list.element','addresses.list.element.unapproved'}:
                start=min(column.data_page_offset,column.dictionary_page_offset)
                excluded.append((start,start+column.total_compressed_size))
    assert all(end<left or start>=right for start,end in sender.calls for left,right in excluded)
    accepted,=app.query(LeadQuery(provider='overture')).items
    assert accepted.field_evidence['geometry']['regional_ranges_sha256']==result['regional_ranges_sha256']
    assert 'regional_artifact_sha256' not in accepted.field_evidence['geometry']
    audit=campaign.snapshot()['state']['calls']
    assert len(audit)==len(sender.calls)
    for call,(start,end) in zip(audit,sender.calls):
        receipt=call['response_fingerprint']
        assert receipt['usage_id']==call['usage_id'] and receipt['execution_id']==campaign.run_id
        assert receipt['body_sha256']==sha256(body[start:end+1]).hexdigest()
        assert receipt['http_status']==206 and receipt['format']=='geoparquet'
    assert 'UNAPPROVED_NESTED_FIELD' not in str(audit)
