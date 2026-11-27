"""Tests are written before the adapted implementation (stdlib unittest).

These are behavioural specifications for a disposable prototype, not production
admission or a replacement of the original local locator's stricter guards.
"""
import json
from pathlib import Path
import unittest

from sandbox import install
install()
import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

import reused


class PrototypeContract(unittest.TestCase):
    def table(self):
        geo=dict(version='1.0.0',primary_column='geometry',columns=dict(geometry=dict(
            encoding='WKB',geometry_types=['Point'],crs=None,bbox=[0,0,10,10])))
        bbox=pa.struct([(x,pa.float64()) for x in ['xmin','ymin','xmax','ymax']])
        schema=pa.schema([pa.field('id',pa.int64()),pa.field('bbox',bbox),
            pa.field('geometry',pa.binary(),metadata={b'custom':b'keep'}),
            pa.field('names',pa.struct([('primary',pa.string())]))],
            metadata={b'geo':json.dumps(geo).encode(),b'source_version':b'synthetic-v1'})
        return pa.Table.from_pylist([
            dict(id=1,bbox=dict(xmin=0,ymin=0,xmax=0,ymax=0),geometry=None,names=dict(primary='edge')),
            dict(id=2,bbox=dict(xmin=1,ymin=1,xmax=1,ymax=1),geometry=None,names=dict(primary=None)),
            dict(id=3,bbox=dict(xmin=10,ymin=10,xmax=10,ymax=10),geometry=None,names=None)],schema=schema)

    def test_01_inclusive_bbox(self):
        t=self.table();r=reused.local_reader(ds.dataset(t),columns=['id','bbox','geometry','names'],bbox=(0,0,10,10),batch_size=1)
        self.assertEqual(r.read_all()['id'].to_pylist(),[1,2,3])

    def test_02_strict_bbox(self):
        r=reused.local_reader(ds.dataset(self.table()),columns=['id','bbox','geometry','names'],bbox=(0,0,10,10),inclusive=False,batch_size=1)
        self.assertEqual(r.read_all()['id'].to_pylist(),[2])

    def test_03_projection(self):
        r=reused.local_reader(ds.dataset(self.table()),columns=['id','bbox'],bbox=None,batch_size=1)
        self.assertEqual(r.schema.names,['id','bbox'])
        self.assertEqual([b.num_rows for b in r],[1,1,1])

    def test_04_geometry_metadata_preserved(self):
        s=reused.geoarrow_schema_adapter(self.table().schema)
        self.assertEqual(s.field('geometry').metadata[b'custom'],b'keep')
        self.assertEqual(s.field('geometry').metadata[b'ARROW:extension:name'],b'geoarrow.wkb')
        self.assertEqual(s.metadata,self.table().schema.metadata)

    def test_05_missing_geometry_is_explicit(self):
        s=self.table().drop(['geometry']).schema
        with self.assertRaisesRegex(ValueError,'geometry_missing'):
            reused.geoarrow_schema_adapter(s)

    def test_06_writer_metadata(self):
        original=self.table().schema; new=reused.geoparquet_output_schema(original)
        oldgeo=json.loads(original.metadata[b'geo']); geo=json.loads(new.metadata[b'geo'])
        self.assertIn('bbox',oldgeo['columns']['geometry'])
        self.assertNotIn('bbox',geo['columns']['geometry'])
        self.assertIn('covering',geo['columns']['geometry'])
        self.assertIsNone(geo['columns']['geometry']['crs'])
        self.assertEqual(new.metadata[b'source_version'],b'synthetic-v1')

    def test_07_decoder_budget_rejects_oversized_batch(self):
        r=reused.local_reader(ds.dataset(self.table()),columns=['id','bbox'],bbox=None,batch_size=1,max_decoded_bytes=1)
        with self.assertRaisesRegex(Exception,'decode_limit'):
            r.read_all()

    def test_08_raw_limit(self):
        r=reused.local_reader(ds.dataset(self.table()),columns=['id','bbox'],bbox=None,batch_size=1,max_raw_records=2)
        self.assertEqual(r.read_all()['id'].to_pylist(),[1,2])

    def test_09_missing_projection(self):
        with self.assertRaisesRegex(ValueError,'schema_incompatible'):
            reused.local_reader(ds.dataset(self.table()),columns=['missing'],bbox=None)

    def test_10_invalid_geometry_type(self):
        s=self.table().schema.set(2,pa.field('geometry',pa.string()))
        with self.assertRaisesRegex(ValueError,'geometry_not_wkb'):
            reused.geoarrow_schema_adapter(s)

    def test_11_no_geometry_projection_works(self):
        r=reused.local_reader(ds.dataset(self.table()),columns=['id'],bbox=None)
        self.assertEqual(r.read_all()['id'].to_pylist(),[1,2,3])

    def test_12_missing_geo_metadata(self):
        with self.assertRaisesRegex(ValueError,'geo_metadata_missing'):
            reused.geoparquet_output_schema(self.table().schema.remove_metadata())


if __name__=='__main__':unittest.main(verbosity=2)
