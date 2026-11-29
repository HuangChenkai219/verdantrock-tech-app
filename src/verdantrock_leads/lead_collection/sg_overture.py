"""Read an approved regional Overture Places projection in bounded local batches."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import struct

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import Field
from shapely import from_wkb
from shapely.errors import GEOSException
from shapely.geometry import box

from ..b2b_sources.models import SafeModel
from ..classifier import classify
from ..config import load_config
from ..multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, official_places_url
from ..multi_source.overture_controlled.parquet import groups_in_bbox
from ..providers import PLACE_DISCOVERY_COLUMNS, adapt_overture
from .errors import LeadError
from .map_sample import MAX_BYTES, MAX_RECORDS, MapSampleManifest, import_projection, singapore_boundary
from .overture_bridge import LICENSE


MIB = 1024 * 1024
COLUMNS = [*PLACE_DISCOVERY_COLUMNS, 'geometry']
REVIEWED_FIELDS = {'company_name', 'address', 'industry_category'}
SOURCE_FIELDS = ('dataset', 'license', 'property', 'record_id', 'update_time')
INDEX_COLUMNS = ('id', 'collection', 'type', 'bbox', 'num_rows', 'num_row_groups',
                 'assets.aws.href', 'assets.aws.file:size')


class RegionalPlacesAsset(VerifiedRegionalParquet):
    """An exact release asset and the admitted SG regional artifact derived from it."""

    byte_size: int = Field(ge=12, le=128 * MIB)
    source_authorization_reference: str = Field(min_length=10, max_length=200, pattern=r'^[A-Za-z0-9:_ -]+$')
    received_at: datetime


class PlacesLimits(SafeModel):
    max_file_bytes: int = Field(default=64 * MIB, ge=12, le=128 * MIB)
    max_rows_examined: int = Field(default=250_000, ge=1, le=1_000_000)
    max_decoded_bytes: int = Field(default=64 * MIB, ge=1, le=256 * MIB)
    max_records: int = Field(default=MAX_RECORDS, ge=1, le=MAX_RECORDS)


def locate_sg_places_assets(file: Path, release: str, *, config_dir='config'):
    """Locate overlapping source fragments in an official STAC index without opening assets."""
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', release):
        raise LeadError('invalid_input')
    file = Path(file)
    info = file.lstat()
    if not stat.S_ISREG(info.st_mode) or not 12 <= info.st_size <= 16 * MIB:
        raise LeadError('invalid_input')
    west, south, east, north = singapore_boundary(config_dir).bounds
    assets = {}
    try:
        with pq.ParquetFile(file, thrift_string_size_limit=4 * MIB, thrift_container_size_limit=100_000) as index:
            if index.metadata.num_rows > 25_000 or set(INDEX_COLUMNS[:6] + ('assets',)) - set(index.schema_arrow.names):
                raise LeadError('invalid_input')
            for batch in index.iter_batches(columns=INDEX_COLUMNS, batch_size=128, use_threads=False):
                for row in batch.to_pylist():
                    if row['collection'] != 'place' or row['type'] != 'Feature':
                        continue
                    bounds = row['bbox']
                    if bounds['xmin'] > east or bounds['xmax'] < west or bounds['ymin'] > north or bounds['ymax'] < south:
                        continue
                    aws = row['assets']['aws']
                    url = aws['href']
                    if not official_places_url(url, release) or type(aws['file:size']) is not int or aws['file:size'] <= 0:
                        raise LeadError('invalid_input')
                    item = dict(fragment=row['id'], url=url, byte_size=aws['file:size'], bbox=bounds,
                                rows=row['num_rows'], row_groups=row['num_row_groups'])
                    if url in assets and assets[url] != item:
                        raise LeadError('source_version_changed')
                    assets[url] = item
    except (pa.ArrowException, AttributeError, TypeError, KeyError, ValueError) as exc:
        if isinstance(exc, LeadError):
            raise
        raise LeadError('invalid_input') from None
    return sorted(assets.values(), key=lambda item: item['url'])


def _require_permission(app, asset):
    permission = app.overture.permission
    if permission is None:
        raise LeadError('rights_denied')
    grant = permission.grant
    now = datetime.now(timezone.utc)
    if (
        asset.country_code != 'SG' or asset.received_at > now
        or permission.synthetic != asset.synthetic or permission.source_version != asset.release
        or grant.provider_id != 'overture' or grant.product_id != 'places' or grant.dataset_id != asset.release
        or grant.contract_reference != asset.source_authorization_reference
        or grant.countries != ['SG'] or grant.identity_kinds != ['place']
        or not REVIEWED_FIELDS <= set(grant.fields) or grant.license_url != 'https://cdla.dev/permissive-2-0/'
        or not grant.reviewed_at <= asset.received_at or not grant.expires_at or now >= grant.expires_at
        or grant.restricted_for_marketing
        or any(value != 'permitted' for value in (
            grant.commercial_internal, grant.b2b_prospecting, grant.crm_storage, grant.retention,
            permission.map_api, permission.map_display, permission.geometry,
        ))
    ):
        raise LeadError('rights_denied')


def _parquet_reader(stream, asset, limits):
    if asset.byte_size > limits.max_file_bytes:
        raise LeadError('resource_limit')
    if stream.read(4) != b'PAR1':
        raise LeadError('invalid_input')
    stream.seek(-8, 2)
    footer, magic = struct.unpack('<I4s', stream.read(8))
    if magic != b'PAR1' or not 0 < footer <= min(4 * MIB, asset.byte_size - 12):
        raise LeadError('invalid_input')
    stream.seek(0)
    digest = sha256()
    received = 0
    while chunk := stream.read(MIB):
        received += len(chunk)
        if received > asset.byte_size:
            raise LeadError('invalid_input')
        digest.update(chunk)
    if received != asset.byte_size or digest.hexdigest() != asset.sha256:
        raise LeadError('invalid_input')
    stream.seek(0)
    return pq.ParquetFile(stream, pre_buffer=False, thrift_string_size_limit=4 * MIB,
                          thrift_container_size_limit=100_000)


def _verify_schema(reader):
    if set(COLUMNS) - set(reader.schema_arrow.names):
        raise LeadError('invalid_input')
    metadata = reader.schema_arrow.metadata or {}
    geo = json.loads(metadata.get(b'geo', b'{}'))
    geometry = geo.get('columns', {}).get('geometry', {})
    crs = geometry.get('crs', {})
    identifier = crs.get('id', {}) if isinstance(crs, dict) else {}
    standard_coordinates = 'crs' not in geometry or identifier in (
        {'authority': 'OGC', 'code': 'CRS84'}, {'authority': 'EPSG', 'code': 4326},
    )
    if geo.get('primary_column') != 'geometry' or geometry.get('encoding') != 'WKB' or not standard_coordinates:
        raise LeadError('invalid_input')


def _project(row, boundary):
    """Keep only the existing place profile. Public contact fields are excluded."""
    geometry = row.pop('geometry')
    if not isinstance(geometry, bytes) or len(geometry) != 21:
        return None, 'invalid_geometry'
    try:
        point = from_wkb(geometry)
    except GEOSException:
        return None, 'invalid_geometry'
    if point.geom_type != 'Point' or point.is_empty or not point.is_valid or point.has_z:
        return None, 'invalid_geometry'
    if not boundary.covers(point):
        return None, 'outside_singapore'
    row['bbox'] = dict(xmin=point.x, xmax=point.x, ymin=point.y, ymax=point.y)
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,200}', row.get('id') or ''):
        return None, 'invalid_place'
    addresses = row.get('addresses') or []
    if not addresses or addresses[0].get('country') != 'SG':
        return None, 'country_not_confirmed'
    row['addresses'] = [{
        key: addresses[0][key] for key in ('country', 'freeform', 'locality') if addresses[0].get(key)
    }]
    name = (row.get('names') or {}).get('primary')
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 500:
        return None, 'invalid_place'
    if any(not value.isprintable() or '@' in value or '://' in value
           for value in (name, row['addresses'][0].get('freeform', 'Singapore'))):
        return None, 'invalid_place'
    row['names'] = {'primary': name.strip()}
    sources = row.get('sources') or []
    if (not sources or not any(item.get('property') == '' for item in sources)
        or any(item.get('license') != LICENSE or not item.get('dataset') for item in sources)):
        return None, 'license_not_admitted'
    row['sources'] = [
        {key: item[key].isoformat() if isinstance(item[key], datetime) else item[key]
         for key in SOURCE_FIELDS if item.get(key) is not None}
        for item in sources
    ]
    if row.get('operating_status') == 'permanently_closed':
        return None, 'closed'
    return row, None


def _collect(reader, boundary, asset, limits, config):
    rows = {}
    statistics = dict(row_groups=0, rows_examined=0, decoded_bytes=0, rejections={}, duplicate_places=0)
    for index in groups_in_bbox(reader.metadata, boundary.bounds):
        group = reader.metadata.row_group(index)
        if statistics['rows_examined'] + group.num_rows > limits.max_rows_examined:
            raise LeadError('resource_limit')
        projected_bytes = sum(
            column.total_uncompressed_size for column in (
                group.column(column_index) for column_index in range(group.num_columns)
            ) if column.path_in_schema.split('.', 1)[0] in COLUMNS
        )
        if statistics['decoded_bytes'] + projected_bytes > limits.max_decoded_bytes:
            raise LeadError('resource_limit')
        statistics['row_groups'] += 1
        for batch in reader.iter_batches(row_groups=[index], columns=COLUMNS, batch_size=128, use_threads=False):
            statistics['rows_examined'] += batch.num_rows
            statistics['decoded_bytes'] += batch.nbytes
            if statistics['decoded_bytes'] > limits.max_decoded_bytes:
                raise LeadError('resource_limit')
            for raw in batch.to_pylist():
                row, reason = _project(raw, boundary)
                if row is not None:
                    place = adapt_overture(row, asset.release, 'SG', 'Singapore')
                    match = classify(place, config.industries, config.scoring, config.taxonomy_map, config.roles)
                    if match.status not in {'matched', 'review'}:
                        reason = 'industry_not_matched'
                if reason:
                    rejections = statistics['rejections']
                    rejections[reason] = rejections.get(reason, 0) + 1
                    continue
                key = row['id']
                if key in rows:
                    if rows[key] != row:
                        raise LeadError('source_version_changed')
                    statistics['duplicate_places'] += 1
                    continue
                if len(rows) >= limits.max_records:
                    raise LeadError('resource_limit')
                rows[key] = row
    return rows, statistics


def import_sg_parquet(app, file: Path, asset: RegionalPlacesAsset, *, limits: PlacesLimits | None = None):
    """Read an admitted local artifact and use the existing isolated place transaction."""
    app.require_write()
    asset = RegionalPlacesAsset.model_validate(asset.model_dump())
    limits = PlacesLimits.model_validate(limits.model_dump()) if limits else PlacesLimits()
    _require_permission(app, asset)
    file = Path(file)
    info = file.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != asset.byte_size:
        raise LeadError('invalid_input')
    boundary = singapore_boundary(app.config_dir).intersection(box(*asset.region_bbox))
    if boundary.is_empty or boundary.area <= 0:
        raise LeadError('invalid_input')
    try:
        with file.open('rb') as stream:
            reader = _parquet_reader(stream, asset, limits)
            try:
                _verify_schema(reader)
                records, statistics = _collect(reader, boundary, asset, limits, load_config(app.config_dir))
            finally:
                reader.close()
    except (pa.ArrowException, AttributeError, TypeError, KeyError, ValueError, struct.error) as exc:
        if isinstance(exc, LeadError):
            raise
        raise LeadError('invalid_input') from None
    batch = json.dumps(list(records.values()), ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if len(batch) > MAX_BYTES:
        raise LeadError('resource_limit')
    manifest = MapSampleManifest(region='Singapore', source_version=asset.release, source_url=asset.official_url,
        sha256=sha256(batch).hexdigest(), source_authorization_reference=asset.source_authorization_reference,
        regional_artifact_sha256=asset.sha256, received_at=asset.received_at, synthetic=asset.synthetic)
    _require_permission(app, asset)
    result = import_projection(app, batch, manifest)
    return dict(result, raw_asset_sha256=asset.sha256, raw_asset_bytes=asset.byte_size, statistics=statistics)
