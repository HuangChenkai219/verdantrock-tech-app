"""Adapted OvertureMaps 2.1.1 local Reader/schema/GeoParquet writer primitives.

Copyright (c) 2024 Overture Maps. MIT; full text: upstream/LICENSE.txt.
Source commit: 3e693010468962c7cac6246904117fd2b42f6a0e.
Modified by VerdantRock, 2026-11-17, OSS-01.2-R3-04-02:
* local Dataset only; explicit projection/batching/budget, no network or CLI;
* keep existing field metadata and validate WKB before adding extension name;
* isolate the GeoParquet schema branch from get_writer, no new dependencies.

This streaming primitive is NOT a replacement for admission, the original
locator's pre-decode expansion bound, atomic results, or business ingestion.
"""
import json
import math
import pyarrow as pa
import pyarrow.compute as pc


def geoarrow_schema_adapter(schema):
    """Port of core.geoarrow_schema_adapter, preserving existing metadata."""
    geometry_field_index=schema.get_field_index('geometry')
    if geometry_field_index<0:raise ValueError('geometry_missing')
    geometry_field=schema.field(geometry_field_index)
    if not (pa.types.is_binary(geometry_field.type) or pa.types.is_large_binary(geometry_field.type)):
        raise ValueError('geometry_not_wkb')
    metadata=dict(geometry_field.metadata or {})
    metadata[b'ARROW:extension:name']=b'geoarrow.wkb'
    geoarrow_geometry_field=geometry_field.with_metadata(metadata)
    return schema.set(geometry_field_index,geoarrow_geometry_field)


def geoparquet_output_schema(schema):
    """GeoParquet branch ported from writers.get_writer, without I/O or CLI."""
    metadata=dict(schema.metadata or {})
    if b'geo' not in metadata:raise ValueError('geo_metadata_missing')
    geo=json.loads(metadata[b'geo'])
    geo_columns=geo['columns']
    if len(geo_columns)!=1:raise IOError('Expected single geom column but encountered multiple.')
    for geom_col_vals in geo_columns.values():
        if 'bbox' in geom_col_vals:
            geom_col_vals.pop('bbox')
        if 'bbox' in schema.names:
            geom_col_vals['covering']={
                'bbox':{'xmin':['bbox','xmin'],'ymin':['bbox','ymin'],
                        'xmax':['bbox','xmax'],'ymax':['bbox','ymax']}}
    metadata[b'geo']=json.dumps(geo).encode('utf-8')
    return schema.with_metadata(metadata)


def bbox_filter(bbox,inclusive=True):
    if bbox is None:return None
    w,s,e,n=bbox
    if not all(math.isfinite(x) for x in bbox) or not (-180<=w<=e<=180 and -90<=s<=n<=90):
        raise ValueError('invalid_bbox')
    # Same expression structure as core._prepare_query; inclusive comparisons
    # intentionally retain VerdantRock's existing boundary semantics.
    if inclusive:
        return ((pc.field('bbox','xmin')<=e)&(pc.field('bbox','xmax')>=w)
                &(pc.field('bbox','ymin')<=n)&(pc.field('bbox','ymax')>=s))
    return ((pc.field('bbox','xmin')<e)&(pc.field('bbox','xmax')>w)
            &(pc.field('bbox','ymin')<n)&(pc.field('bbox','ymax')>s))


def local_reader(dataset,*,columns,bbox=None,inclusive=True,batch_size=64,
                 max_raw_records=1000000,max_decoded_bytes=128*1024*1024):
    """Adapt core._record_batch_reader_from_dataset; no new format decoder.

    Budget is decoded RecordBatch bytes, NOT an RSS cap or pre-decode bound.
    Raw limit counts filtered rows before business mapping, like the Provider.
    """
    if not 1<=batch_size<=8192 or max_raw_records<1 or max_decoded_bytes<1:raise ValueError('invalid_limits')
    if len(set(columns))!=len(columns) or set(columns)-set(dataset.schema.names):raise ValueError('schema_incompatible')
    schema=pa.schema([dataset.schema.field(c) for c in columns],metadata=dataset.schema.metadata)
    if 'geometry' in columns:schema=geoarrow_schema_adapter(schema)
    batches=dataset.scanner(columns=columns,filter=bbox_filter(bbox,inclusive),batch_size=batch_size,
        use_threads=False,batch_readahead=1,fragment_readahead=1).to_batches()
    def non_empty_batches():
        seen=decoded=0
        for batch in batches:
            decoded+=batch.nbytes
            if decoded>max_decoded_bytes:raise ValueError('decode_limit')
            if batch.num_rows==0:continue
            remaining=max_raw_records-seen
            if remaining<=0:return
            taken=batch.slice(0,remaining)
            seen+=taken.num_rows
            yield taken
            if seen>=max_raw_records:return
    return pa.RecordBatchReader.from_batches(schema,non_empty_batches())
