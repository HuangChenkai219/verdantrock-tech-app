"""Safe alternative when a STAC directory has no file-level spatial index.

The trusted host supplies a verified, bounded regional GeoParquet *as bytes*.
No caller file path, URL reader, remote filesystem, glob or auto-download exists.
Official Parquet bbox statistics prune row groups, followed by exact row checks.
Reading documentation or synthetic evidence does not admit real Overture data.
"""
from dataclasses import dataclass
from hashlib import sha256
import math
import re
from urllib.parse import urlsplit

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import Field, model_validator

from ...b2b_sources.models import SafeModel
from .parquet import groups_in_bbox


class LocatorError(ValueError):
    pass


AWS_PLACES_HOSTS = frozenset({
    'overturemaps-us-west-2.s3.amazonaws.com',
    'overturemaps-us-west-2.s3.us-west-2.amazonaws.com',
})


def official_places_url(value, release):
    parts = urlsplit(value)
    prefix = f'/release/{release}/theme=places/type=place/'
    return (parts.scheme == 'https' and parts.hostname in AWS_PLACES_HOSTS and parts.port in {None, 443}
            and not (parts.username or parts.password or parts.query or parts.fragment)
            and parts.path.startswith(prefix)
            and bool(re.fullmatch(r'part-[a-zA-Z0-9_-]+(?:\.(?:zstd|snappy))?\.parquet', parts.path[len(prefix):])))


def _bbox(value):
    w, s, e, n = value
    if not all(math.isfinite(v) for v in value) or not (-180 <= w <= e <= 180 and -90 <= s <= n <= 90):
        raise LocatorError('invalid_bbox')
    return value


class VerifiedRegionalParquet(SafeModel):
    asset_id: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,100}$')
    release: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}\.\d+$')
    official_url: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    byte_size: int = Field(ge=12, le=2097152)
    country_code: str = Field(pattern=r'^[A-Z]{2}$')
    region_bbox: tuple[float, float, float, float]
    synthetic: bool

    @model_validator(mode='after')
    def scope(self):
        if not official_places_url(self.official_url, self.release):
            raise ValueError('asset_url_not_allowed')
        _bbox(self.region_bbox)
        return self


def _open_verified(asset, raw, bbox, max_bytes, max_records, max_scanned):
    asset = VerifiedRegionalParquet.model_validate(asset.model_dump())
    w, s, e, n = _bbox(bbox)
    aw, ass, ae, an = asset.region_bbox
    if w < aw or s < ass or e > ae or n > an:
        raise LocatorError('regional_scope')
    if type(raw) is not bytes or len(raw) != asset.byte_size or sha256(raw).hexdigest() != asset.sha256:
        raise LocatorError('asset_changed')
    if not 1 <= max_records <= 1000 or not 1 <= max_scanned <= 10000 or not 12 <= max_bytes <= 2097152:
        raise LocatorError('invalid_limits')
    if len(raw) > max_bytes:
        raise LocatorError('byte_limit')
    try:
        file = pq.ParquetFile(pa.BufferReader(raw), pre_buffer=False)
        if not {'id', 'bbox', 'names'} <= set(file.schema_arrow.names):
            raise LocatorError('schema_incompatible')
    except (pa.ArrowException, KeyError, TypeError, OverflowError):
        raise LocatorError('schema_incompatible') from None
    return asset, (w, s, e, n), file


def _decoded_upper(group):
    # Fail before decode for oversized columns, accounting repeated values.
    return sum((group.column(i).num_values + 1) * (group.column(i).total_uncompressed_size + 128) + 4096
               for i in range(group.num_columns))


@dataclass(frozen=True)
class _AuthorizedScan:
    raw: bytes
    sha256: str
    bbox: tuple[float, float, float, float]
    ranges: tuple[tuple[int, int], ...]
    max_records: int


def _authorize_experimental_scan(asset, raw, *, bbox, max_bytes, max_records, max_scanned, max_decoded_bytes):
    """Bind the one admitted asset to exact inclusive physical row ranges."""
    asset, bbox, file = _open_verified(asset, raw, bbox, max_bytes, max_records, max_scanned)
    if not asset.synthetic:
        raise LocatorError('experiment_requires_synthetic')
    schema = file.schema_arrow
    positions = schema.field('bbox').type
    fields = {'xmin', 'ymin', 'xmax', 'ymax'}
    if (schema.field('id').type != pa.string() or
            schema.field('names').type != pa.struct([('primary', pa.string())]) or
            not pa.types.is_struct(positions) or len(positions) != len(fields) or
            {f.name for f in positions} != fields or any(f.type != pa.float64() for f in positions)):
        raise LocatorError('experimental_schema')
    # SQL constrains returned ordinals; it does not guarantee physical row-group pruning.
    if file.metadata.num_rows > max_scanned:
        raise LocatorError('scan_limit')
    selected = set(groups_in_bbox(file.metadata, bbox))
    ranges, offset, upper = [], 0, 0
    for index in range(file.metadata.num_row_groups):
        group = file.metadata.row_group(index)
        end = offset + group.num_rows
        upper += _decoded_upper(group)
        if upper > max_decoded_bytes:
            raise LocatorError('decode_limit')
        if index in selected and end > offset:
            if ranges and ranges[-1][1] == offset - 1:
                ranges[-1] = (ranges[-1][0], end - 1)
            else:
                ranges.append((offset, end - 1))
        offset = end
    return _AuthorizedScan(raw, asset.sha256, bbox, tuple(ranges), max_records)


def select_local_records(asset: VerifiedRegionalParquet, raw: bytes, *, bbox,
                         max_bytes=2097152, max_records=100, max_scanned=1000,
                         max_decoded_bytes=4194304):
    """Return atomic bounded results from bytes admitted by a trusted host.

    The host must bind this manifest to independent source/license admission.
    A matching digest establishes integrity, never provenance or business rights.
    Real caller-provided manifests are not exposed by the offline fixture runner.
    """
    asset, bbox, file = _open_verified(asset, raw, bbox, max_bytes, max_records, max_scanned)
    w, s, e, n = bbox
    try:
        rows, groups, scanned, decoded = [], [], 0, 0
        for index in groups_in_bbox(file.metadata, bbox):
            group = file.metadata.row_group(index)
            if scanned + group.num_rows > max_scanned:
                raise LocatorError('scan_limit')
            upper = _decoded_upper(group)
            if decoded + upper > max_decoded_bytes:
                raise LocatorError('decode_limit')
            groups.append(index)
            for batch in file.iter_batches(row_groups=[index], columns=['id', 'bbox', 'names'], batch_size=1, use_threads=False):
                scanned += batch.num_rows
                decoded += batch.nbytes
                if decoded > max_decoded_bytes:
                    raise LocatorError('decode_limit')
                for row in batch.to_pylist():
                    b = row['bbox']
                    x1, y1, x2, y2 = _bbox((b['xmin'], b['ymin'], b['xmax'], b['ymax']))
                    if x1 > e or x2 < w or y1 > n or y2 < s:
                        continue
                    if len(rows) >= max_records:
                        raise LocatorError('record_limit')
                    rows.append(row)
    except (pa.ArrowException, KeyError, TypeError, OverflowError):
        raise LocatorError('schema_incompatible') from None
    return dict(records=rows, row_groups_read=groups, scanned=scanned, decoded_bytes=decoded,
                network_requests=0, strategy='verified_local_regional_parquet',
                synthetic=asset.synthetic, source_version=asset.release, asset_id=asset.asset_id)
