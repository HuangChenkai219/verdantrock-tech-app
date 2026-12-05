"""Actual local Parquet decoder behind mock HTTP; not a live Overture sample."""
import hashlib
import io
import json
import re
import struct

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from test_m1_3_1_transport import setup,Response,http
from verdantrock_leads.multi_source.overture_controlled.http import ORIGIN


def parquet_bytes(*,contacts=False,statistics=True,rows=1):
    values=[]
    for i in range(rows):
        row=dict(id=f'fixture-{i}',version=1,names={'primary':'SYNTHETIC CONCRETE PTE. LTD.'},
            basic_category='concrete_manufacturer',taxonomy={'primary':'concrete_manufacturer'},
            addresses=[{'country':'SG','freeform':'SYNTHETIC ADDRESS'}],
            sources=[{'property':'','dataset':'meta','license':'CDLA-Permissive-2.0'}],
            bbox={'xmin':103.76,'xmax':103.76,'ymin':1.35,'ymax':1.35},operating_status='open')
        if contacts:row['phones']=['UNAPPROVED_CONTACT_SENTINEL']
        values.append(row)
    out=pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pylist(values),out,compression='NONE',write_statistics=statistics)
    return out.getvalue().to_pybytes()


class RangeSender:
    def __init__(self,body,etag='"fixture-etag"'):
        self.body=body;self.etag=etag;self.calls=[]
    def request(self,method,url,**kw):
        start,end=map(int,re.fullmatch(r'bytes=(\d+)-(\d+)',kw['headers']['Range']).groups())
        self.calls.append((start,end))
        assert kw['headers']['If-Match']==self.etag
        return Response(self.body[start:end+1],206,{'Content-Range':f'bytes {start}-{end}/{len(self.body)}','ETag':self.etag})


def prepared(tmp_path,body,**caps):
    c=setup(tmp_path,**caps)
    asset=dict(url=ORIGIN+'/release/fixture-release/theme=places/type=place/fixture.parquet',size=len(body),etag='"fixture-etag"')
    length=struct.unpack('<I',body[-8:-4])[0]
    c.checkpoint('running',release='fixture-release',assets=[asset],
        footer_sha256={asset['url']:hashlib.sha256(body[-8-length:-8]).hexdigest()})
    sender=RangeSender(body)
    return c,asset,http(c,sender),sender


def test_real_parquet_decode_uses_only_controlled_http_and_existing_nine_columns(tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled.parquet import batches
    import pyarrow.fs as fs
    monkeypatch.setattr(fs,'S3FileSystem',lambda *a,**k:pytest.fail('native S3 forbidden'))
    c,asset,h,sender=prepared(tmp_path,parquet_bytes())
    values=[b.to_pylist()[0] for b in batches(h,asset,(103.7,1.3,103.8,1.4))]
    assert len(values)==1 and values[0]['id']=='fixture-0'
    assert c.snapshot()['requests']==len(sender.calls)
    assert c.snapshot()['state']['bytes_received']==sum(b-a+1 for a,b in sender.calls)
    assert c.snapshot()['state']['scanned']==1 and 0<c.snapshot()['state']['decoded_bytes']<=16*1024**2


def test_selected_column_reads_do_not_fetch_contact_pages(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.parquet import batches
    body=parquet_bytes(contacts=True,statistics=False)
    # This fixture's footer contains schema names, but no unselected business values.
    c,asset,h,sender=prepared(tmp_path,body)
    rows=[b.to_pylist() for b in batches(h,asset,(103.7,1.3,103.8,1.4))]
    metadata=pq.ParquetFile(io.BytesIO(body)).metadata.row_group(0)
    contact=next(metadata.column(i) for i in range(metadata.num_columns) if metadata.column(i).path_in_schema.startswith('phones.'))
    start=min(contact.data_page_offset,contact.dictionary_page_offset)
    end=start+contact.total_compressed_size
    assert all(b<start or a>=end for a,b in sender.calls)
    assert 'phones' not in rows[0][0]


def test_ordinary_parquet_footer_can_contain_unselected_contact_values():
    import struct
    body=parquet_bytes(contacts=True)
    length=struct.unpack('<I',body[-8:-4])[0]
    assert b'UNAPPROVED_CONTACT_SENTINEL' in body[-8-length:-8]


@pytest.mark.parametrize('caps,code',[({'max_decoded_bytes':1},'row_group_too_large'),({'max_scanned':1},'scan_limit')])
def test_metadata_bounds_block_before_unsafe_decode(tmp_path,caps,code):
    from verdantrock_leads.multi_source.overture_controlled.parquet import batches
    c,asset,h,sender=prepared(tmp_path,parquet_bytes(rows=2),**caps)
    with pytest.raises(Exception,match=code):list(batches(h,asset,(103.7,1.3,103.8,1.4)))
    assert c.snapshot()['state']['scanned']==0


def test_unreviewed_footer_is_blocked_before_any_http(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile
    c,asset,h,sender=prepared(tmp_path,parquet_bytes())
    c.checkpoint('running',footer_sha256={})
    with pytest.raises(Exception,match='admission_required'):RangeFile(h,asset)
    assert not sender.calls and c.snapshot()['requests']==0


def test_worker_large_footer_is_partitioned_and_fingerprinted_as_one_body():
    from types import SimpleNamespace
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile, WORKER_FOOTER_RANGE_BYTES

    footer = b'fixture-footer' * 100_000
    body = b'PAR1' + b'unselected data' + footer + struct.pack('<I4s', len(footer), b'PAR1')
    asset = {'url': 'https://fixture.invalid/asset.parquet', 'size': len(body), 'etag': '"fixture-etag"'}
    requests = []
    fingerprints = []

    def receive(operation, url, *, byte_range, asset):
        assert operation == 'range' and url == asset['url'] and asset['etag'] == '"fixture-etag"'
        start, end = byte_range
        requests.append(byte_range)
        return body[start:end + 1]

    campaign = SimpleNamespace(snapshot=lambda: {'state': {'footer_policy': 'checkpoint_before_decode'}},
                               caps=SimpleNamespace(max_response_bytes=2 * 1024**2),
                               checkpoint_footer=fingerprints.append)
    view = RangeFile(SimpleNamespace(campaign=campaign, worker_bound=True, get=receive), asset)

    assert requests[:2] == [(0, 3), (len(body) - 8, len(body) - 1)]
    ranges = requests[2:]
    assert len(ranges) > 1 and all(end - start + 1 <= WORKER_FOOTER_RANGE_BYTES for start, end in ranges)
    assert [start for start, _ in ranges[1:]] == [end + 1 for _, end in ranges[:-1]]
    assert ranges[0][0] == view.footer_start and ranges[-1][1] == len(body) - 9
    assert fingerprints == [hashlib.sha256(footer).hexdigest()]


def test_worker_splits_approved_adjacent_columns_that_exceed_response_cap():
    from types import SimpleNamespace
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile

    body = parquet_bytes(contacts=True, statistics=False)
    asset = {'url': 'https://fixture.invalid/asset.parquet', 'size': len(body), 'etag': '"fixture-etag"'}
    group = pq.ParquetFile(io.BytesIO(body)).metadata.row_group(0)
    columns = [group.column(index) for index in range(group.num_columns)]
    selected = [column for column in columns if not column.path_in_schema.startswith('phones.')]
    expected_bytes = set()
    for column in selected:
        start = min(column.data_page_offset, column.dictionary_page_offset)
        expected_bytes.update(range(start, start + column.total_compressed_size))
    cap = 512
    requests = []

    def receive(operation, url, *, byte_range, asset):
        assert operation == 'range' and url == asset['url'] and asset['etag'] == '"fixture-etag"'
        start, end = byte_range
        assert end - start + 1 <= cap
        requests.append(byte_range)
        return body[start:end + 1]

    campaign = SimpleNamespace(snapshot=lambda: {'state': {'footer_policy': 'checkpoint_before_decode'}},
                               caps=SimpleNamespace(max_response_bytes=cap), checkpoint_footer=lambda _sha: None)
    reader = RangeFile(SimpleNamespace(campaign=campaign, worker_bound=True, get=receive), asset)
    request_count = len(requests)
    reader.select_group(pq.ParquetFile(io.BytesIO(body)).metadata, 0, 1024**2, 1,
                        physical_columns={column.path_in_schema for column in selected})
    requests = requests[request_count:]
    transferred = [index for start, end in requests for index in range(start, end + 1)]
    assert len(expected_bytes) > cap and len(requests) > 1
    assert len(set(transferred)) == len(transferred)
    assert set(transferred) == expected_bytes


def test_bad_etag_or_footer_hash_stops_and_does_not_fallback(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile
    c,asset,h,sender=prepared(tmp_path,parquet_bytes())
    sender.etag='"changed"'
    # Send a wrong response ETag while accepting the original If-Match request.
    original=sender.request
    def wrong(method,url,**kwargs):
        sender.etag='"fixture-etag"';r=original(method,url,**kwargs);r.headers['ETag']='"changed"';return r
    sender.request=wrong
    with pytest.raises(Exception,match='asset_changed'):RangeFile(h,asset)
    assert len(sender.calls)==1


def test_footer_hash_mismatch_fails_before_any_column_data_read(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile
    c,asset,h,sender=prepared(tmp_path,parquet_bytes())
    c.checkpoint('running',footer_sha256={asset['url']:'0'*64})
    with pytest.raises(Exception,match='asset_changed'):RangeFile(h,asset)
    assert len(sender.calls)==3
