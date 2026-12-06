"""Read an approved regional Overture Places projection in bounded local batches."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import stat
import struct
from time import perf_counter

import psutil
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pydantic import Field, model_validator
from shapely import from_wkb
from shapely.errors import GEOSException
from shapely.geometry import box

from ..b2b_sources.models import SafeModel
from ..classifier import classify
from ..config import load_config
from ..multi_source.overture_controlled import TrialError
from ..multi_source.overture_controlled.http import ControlledHTTP
from ..multi_source.overture_controlled.local_locator import VerifiedRegionalParquet, official_places_url
from ..multi_source.overture_controlled.parquet import RangeFile, groups_in_bbox
from ..providers import PLACE_DISCOVERY_COLUMNS, adapt_overture
from .contracts import fingerprint
from .errors import LeadError
from .map_sample import (MAX_BYTES, MAX_RECORDS, MapSampleManifest, RegionalGroupReceipt,
                         committed_region_groups, import_projection, singapore_boundary)
from .overture_bridge import admitted_places_source


MIB = 1024 * 1024
COLUMNS = [*PLACE_DISCOVERY_COLUMNS, 'geometry']
REVIEWED_FIELDS = {'company_name', 'address', 'industry_category'}
SOURCE_FIELDS = ('dataset', 'license', 'property', 'record_id', 'update_time')
INDEX_COLUMNS = ('id', 'collection', 'type', 'bbox', 'num_rows', 'num_row_groups',
                 'assets.aws.href', 'assets.aws.file:size')
REQUIRED_LEAVES = frozenset({
    'id','version','geometry','names.primary','taxonomy.primary','addresses.list.element.country',
    'sources.list.element.property','sources.list.element.dataset','sources.list.element.license',
    'bbox.xmin','bbox.ymin','bbox.xmax','bbox.ymax',
})
OPTIONAL_LEAVES = frozenset({
    'basic_category','operating_status','addresses.list.element.freeform','addresses.list.element.locality',
    'taxonomy.hierarchy.list.element','taxonomy.alternates.list.element',
    'sources.list.element.record_id','sources.list.element.update_time',
})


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


class RegionalPlacesRangeScope(SafeModel):
    """Bound to one official asset, one current grant and one approved Singapore window."""

    release: str = Field(pattern=r'^\d{4}-\d{2}-\d{2}\.\d+$')
    official_url: str
    expected_size: int = Field(ge=12, le=2**40)
    etag: str | None = Field(default=None,pattern=r'^"[A-Za-z0-9-]{1,100}"$')
    country_code: str = 'SG'
    region_bbox: tuple[float, float, float, float]
    source_authorization_reference: str = Field(min_length=10, max_length=200, pattern=r'^[A-Za-z0-9:_ -]+$')
    received_at: datetime
    synthetic: bool

    @model_validator(mode='after')
    def validate_scope(self):
        w,s,e,n=self.region_bbox
        if (self.country_code!='SG' or not official_places_url(self.official_url,self.release)
            or not all(isfinite(value) for value in self.region_bbox)
            or not (-180<=w<e<=180 and -90<=s<n<=90) or self.received_at.utcoffset() is None):
            raise ValueError('invalid_regional_scope')
        return self

    @property
    def transport_asset(self):
        return {'url':self.official_url,'size':self.expected_size,'etag':self.etag}

    @property
    def scope_hash(self):
        return fingerprint(self.model_dump(mode='json',exclude={'received_at'})|{
            'columns':sorted(REQUIRED_LEAVES|OPTIONAL_LEAVES),'format':'sg_places_ranges.v1'})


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
        or grant.restricted_for_marketing or not permission.storage_permitted
        or any(value != 'permitted' for value in (
            grant.commercial_internal, grant.b2b_prospecting, grant.retention,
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


class PlacesSchemaError(LeadError):
    """Classify a known schema failure without serializing its source contents."""

    def __init__(self, reason, *, code='invalid_input'):
        super().__init__(code)
        self.reason = reason


def _verify_schema(reader):
    try:
        schema = reader.schema_arrow
    except (OSError, pa.ArrowException):
        raise PlacesSchemaError('parquet_arrow_schema') from None
    if set(COLUMNS) - set(schema.names):
        raise PlacesSchemaError('parquet_required_columns')
    metadata = schema.metadata or {}
    try:
        geo = json.loads(metadata.get(b'geo', b'{}'))
        geometry = geo.get('columns', {}).get('geometry', {})
        crs = geometry.get('crs', {})
    except (UnicodeError, ValueError, AttributeError):
        raise PlacesSchemaError('geoparquet_metadata') from None
    identifier = crs.get('id', {}) if isinstance(crs, dict) else {}
    standard_coordinates = 'crs' not in geometry or identifier in (
        {'authority': 'OGC', 'code': 'CRS84'}, {'authority': 'EPSG', 'code': 4326},
    )
    if geo.get('primary_column') != 'geometry' or geometry.get('encoding') != 'WKB' or not standard_coordinates:
        raise PlacesSchemaError('geoparquet_metadata')


def _project(row, boundary, permission):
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
    if (not sources or len(sources)>64 or any(not admitted_places_source(item,permission)
        or not item.get('dataset') for item in sources) or not any(item.get('property') == '' for item in sources)):
        return None, 'license_not_admitted'
    if permission.regional_profile is not None:
        # Exclude source record IDs, timestamps and pointers belonging to fields
        # outside the approved Places projection, while retaining attribution.
        sources = [{'dataset':item['dataset'],'license':item['license'],'property':'' if item.get('property')=='' else 'field'}
                   for item in sources]
    row['sources'] = [
        {key: item[key].isoformat() if isinstance(item[key], datetime) else item[key]
         for key in SOURCE_FIELDS if item.get(key) is not None}
        for item in sources
    ]
    if row.get('operating_status') == 'permanently_closed':
        return None, 'closed'
    return row, None


def _dictionary_paths(fields, prefix=''):
    for field in fields:
        path = prefix+field.name
        kind = field.type
        if pa.types.is_dictionary(kind) and (pa.types.is_string(kind.value_type) or pa.types.is_binary(kind.value_type)):
            yield path
        elif pa.types.is_struct(kind):
            yield from _dictionary_paths(kind, path+'.')
        elif pa.types.is_list(kind) or pa.types.is_large_list(kind):
            yield from _dictionary_paths((kind.value_field,), path+'.list.')


def _decode_sizes(array):
    kind = array.type
    overhead = 128*len(array)
    if pa.types.is_dictionary(kind):
        if not (pa.types.is_binary(kind.value_type) or pa.types.is_string(kind.value_type)):
            raise TrialError('row_group_too_large')
        sizes = pc.take(pc.binary_length(array.dictionary), array.indices)
        payload = pc.sum(sizes).as_py() or 0
        return payload+5*len(array), overhead+4*payload
    if pa.types.is_struct(kind):
        children = [_decode_sizes(array.field(i)) for i in range(kind.num_fields)]
        return len(array)+sum(x[0] for x in children), overhead+sum(x[1] for x in children)
    if pa.types.is_list(kind) or pa.types.is_large_list(kind):
        begin, end = array.offsets[0].as_py(), array.offsets[-1].as_py()
        decoded, materialized = _decode_sizes(array.values.slice(begin,end-begin))
        return decoded+9*len(array)+8, overhead+materialized
    if pa.types.is_integer(kind) or pa.types.is_floating(kind) or pa.types.is_boolean(kind):
        return array.nbytes, overhead+array.nbytes
    if pa.types.is_string(kind) or pa.types.is_binary(kind):
        return array.nbytes, overhead+4*array.nbytes
    raise TrialError('row_group_too_large')


def _collect(reader, boundary, asset, limits, config, permission, *, columns=COLUMNS, remote=None,
             dictionary_columns=None, commit_group=None, committed_groups=()):
    rows = {}
    process=psutil.Process() if remote else None
    statistics = dict(row_groups=0, rows_examined=0, decoded_bytes=0, rejections={}, duplicate_places=0)
    indexes = list(groups_in_bbox(reader.metadata,boundary.bounds))
    plans = None
    if remote and getattr(remote.http.campaign,'group_budgeting',False):
        campaign = remote.http.campaign
        completed = campaign.completed_group_prefix
        if indexes[:len(completed)] != completed:
            raise TrialError('asset_changed')
        if not set(committed_groups).issubset(indexes):
            raise TrialError('asset_changed')
        completed = set(completed) | set(committed_groups)
        all_plans = {index:remote.group_plan(reader.metadata,index,physical_columns=columns,
                                             dictionary_columns=dictionary_columns) for index in indexes}
        plans = {index: plan for index, plan in all_plans.items() if index not in completed}
        indexes = list(plans)
        preparation = campaign.snapshot()['state']
        facts = []
        for index,(count,upper,_,ranges) in all_plans.items():
            group_bytes = sum(end-start for start,end in ranges)
            facts.append(dict(index=index, rows=count, requests=len(ranges), bytes=group_bytes,
                decode_bytes_upper=upper, working_buffers_estimate_bytes=upper+2*(group_bytes+preparation['bytes_received']),
                interval_seconds=campaign.approval.minimum_interval_seconds*len(ranges),
                committed=index in completed, commit_disk_bytes_actual=None))
        campaign.checkpoint_group_plan(dict(groups=len(plans),skipped_groups=len(completed),
                rows=sum(plan[0] for plan in plans.values()),
                ranges=sum(len(plan[3]) for plan in plans.values()),
                bytes=sum(end-start for plan in plans.values() for start,end in plan[3]),
                row_groups=facts, peak_group_decode_bytes_upper=max((row['decode_bytes_upper'] for row in facts),default=0),
                peak_working_buffers_estimate_bytes=max((row['working_buffers_estimate_bytes'] for row in facts),default=0),
                setup_requests=len(preparation['calls']), setup_bytes=preparation['bytes_received'],
                retained_raw_disk_bytes=0, projection_transaction_bytes_limit=MAX_BYTES,
                run_requests_limit=campaign.approval.maximum_requests_per_run,
                daily_requests_limit=campaign.approval.maximum_requests_per_day,
                run_duration_limit_seconds=int((campaign.approval.valid_until-campaign.approval.valid_from).total_seconds()),
                run_output_limit=limits.max_records, run_decode_bytes_limit=limits.max_decoded_bytes))
        batch_group = getattr(campaign, 'batch_group_index', None)
        if batch_group is not None:
            if not indexes or indexes[0] != batch_group:
                raise TrialError('asset_changed')
            indexes = [batch_group]
        statistics['completed_groups'] = []
    for index in indexes:
        group = reader.metadata.row_group(index)
        plan = plans[index] if plans is not None else None
        decoded_base = statistics['decoded_bytes'] if commit_group is not None else 0
        decoded_remaining = limits.max_decoded_bytes - (statistics['decoded_bytes'] - decoded_base)
        if plan is not None:
            guard = campaign.fits_group_budget(plan[3])
            if guard is None:
                guard = remote.group_resource_limit(index,plan,decoded_remaining,
                                                   limits.max_rows_examined-statistics['rows_examined'])
            if guard:
                if not statistics['completed_groups']:
                    raise TrialError(guard)
                statistics['budget_stop'] = guard
                break
        if statistics['rows_examined'] + group.num_rows > limits.max_rows_examined:
            raise LeadError('resource_limit')
        projected_bytes = sum(
            column.total_uncompressed_size for column in (
                group.column(column_index) for column_index in range(group.num_columns)
            ) if (column.path_in_schema in columns if remote else column.path_in_schema.split('.', 1)[0] in columns)
        )
        if projected_bytes > decoded_remaining:
            raise LeadError('resource_limit')
        statistics['row_groups'] += 1
        if commit_group is not None:
            call_start = len(campaign.snapshot()['state']['calls'])
        output_full = False
        if remote:
            remote.select_group(reader.metadata,index,decoded_remaining,
                                limits.max_rows_examined-statistics['rows_examined'],physical_columns=columns,
                                dictionary_columns=dictionary_columns,plan=plan)
        for batch in reader.iter_batches(row_groups=[index], columns=columns, batch_size=128, use_threads=False):
            if process:
                statistics['peak_sampled_rss_bytes']=max(statistics.get('peak_sampled_rss_bytes',0),process.memory_info().rss)
            statistics['rows_examined'] += batch.num_rows
            if dictionary_columns is None:
                statistics['decoded_bytes'] += batch.nbytes
            else:
                sizes = [_decode_sizes(array) for array in batch.columns]
                if sum(size[1] for size in sizes) > limits.max_decoded_bytes:
                    raise TrialError('row_group_too_large')
                statistics['decoded_bytes'] += sum(size[0] for size in sizes)
            if statistics['decoded_bytes'] - decoded_base > limits.max_decoded_bytes:
                raise LeadError('resource_limit')
            for raw in batch.to_pylist():
                row, reason = _project(raw, boundary, permission)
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
                if len(rows) + statistics.get('committed_records', 0) >= limits.max_records:
                    if commit_group is None:
                        raise LeadError('resource_limit')
                    output_full = True
                    break
                rows[key] = row
            if output_full:
                break
        if remote:
            remote.release_group()
        if output_full:
            statistics['budget_stop'] = 'output_limit'
            if not statistics['completed_groups']:
                raise LeadError('resource_limit')
            break
        if commit_group is not None:
            result = commit_group(index, rows, call_start)
            statistics['committed_records'] = statistics.get('committed_records', 0) + result['processed_records']
            statistics['committed_projection_bytes'] = statistics.get('committed_projection_bytes', 0) + result['received_bytes']
            outcomes = statistics.setdefault('outcomes', {'new':0, 'duplicate':0, 'updated':0, 'review':0})
            for status,value in result['outcomes'].items():
                outcomes[status] += value
            rows.clear()
        if plan is not None:
            statistics['completed_groups'].append(index)
    return rows, statistics


def _regional_columns(reader, permission, *, receipt=None, excluded_statistics_policy=None,
                      unreviewed_metadata_policy=None):
    if not reader.metadata.num_row_groups or reader.metadata.num_columns > 512 or reader.metadata.num_row_groups > 4096:
        raise PlacesSchemaError('parquet_structure_bounds')
    if any('.' in name for name in reader.schema_arrow.names):
        raise PlacesSchemaError('parquet_ambiguous_fields', code='rights_denied')
    unreviewed_entries = len(set(reader.schema_arrow.metadata or ()) - {b'geo', b'ARROW:schema'})
    if unreviewed_entries and unreviewed_metadata_policy != 'transient_ignore':
        if receipt is not None:
            receipt({'unreviewed_metadata_entries': unreviewed_entries})
        raise PlacesSchemaError('parquet_unreviewed_metadata', code='rights_denied')
    wanted=REQUIRED_LEAVES|OPTIONAL_LEAVES
    if permission.regional_profile is not None:
        wanted=wanted-{'sources.list.element.record_id','sources.list.element.update_time'}
    selected={}
    transient_footer = excluded_statistics_policy == 'transient_structure_only'
    excluded_column_chunks=0
    excluded_statistics=0
    external_columns=0
    for index in range(reader.metadata.num_row_groups):
        group=reader.metadata.row_group(index)
        columns=[group.column(i) for i in range(group.num_columns)]
        for column in columns:
            if column.file_path:
                external_columns+=1
            if column.path_in_schema in wanted:
                selected[column.path_in_schema]=column.physical_type
            else:
                excluded_column_chunks+=1
                # Arrow's is_stats_set checks encoded values in native memory.
                # The transient policy skips even that check on excluded columns.
                if not transient_footer and column.is_stats_set:
                    excluded_statistics+=1
    missing=sorted(REQUIRED_LEAVES-set(selected))
    if receipt is not None:
        observed = dict(column_count=reader.metadata.num_columns,row_group_count=reader.metadata.num_row_groups,
                        permitted_physical_types=selected,missing_permitted_columns=missing,
                        external_columns=external_columns)
        if transient_footer:
            observed.update(excluded_statistics_policy=excluded_statistics_policy,
                            excluded_column_chunks=excluded_column_chunks)
        else:
            observed['excluded_statistics'] = excluded_statistics
        if unreviewed_entries:
            observed['unreviewed_metadata_entries'] = unreviewed_entries
        receipt(observed)
    if excluded_statistics:
        raise PlacesSchemaError('parquet_excluded_statistics', code='rights_denied')
    if missing:
        raise PlacesSchemaError('parquet_required_leaves')
    if external_columns:
        raise PlacesSchemaError('parquet_external_columns')
    return sorted(selected)


def import_sg_controlled_ranges(app, http:ControlledHTTP, scope:RegionalPlacesRangeScope, *,limits:PlacesLimits|None=None):
    """Commit only a Singapore projection read under an existing controlled campaign."""
    app.require_write()
    scope=RegionalPlacesRangeScope.model_validate(scope.model_dump())
    limits=PlacesLimits.model_validate(limits.model_dump()) if limits else PlacesLimits()
    _require_permission(app,scope)
    campaign=http.campaign
    campaign.check_approval(campaign.approval)
    worker_bound = getattr(http, 'worker_bound', False)
    commit_complete_groups = worker_bound and campaign.commit_complete_groups
    excluded_statistics_policy = campaign.excluded_footer_statistics if worker_bound else None
    unreviewed_metadata_policy = campaign.unreviewed_footer_metadata if worker_bound else None
    before=campaign.snapshot()['state']
    if (campaign.approval.synthetic!=scope.synthetic or before.get('regional_scope_sha256')!=scope.scope_hash
        or before.get('assets')!=[scope.transport_asset] or before.get('release')!=scope.release):
        raise LeadError('rights_denied')
    local_boundary=singapore_boundary(app.config_dir)
    w,s,e,n=scope.region_bbox
    # Epsilon is unnecessary because the same audited boundary defines the bounds.
    west,south,east,north=local_boundary.bounds
    if w<west or s<south or e>east or n>north:
        raise LeadError('rights_denied')
    boundary=local_boundary.intersection(box(*scope.region_bbox))
    if boundary.is_empty or boundary.area<=0:
        raise LeadError('invalid_input')
    started=perf_counter()
    process=psutil.Process()
    initial_rss=process.memory_info().rss

    def import_records(records, calls, group=None):
        receipt = fingerprint(dict(scope=scope.scope_hash, ranges=_complete_ranges(calls)))
        payload = json.dumps(list(records.values()), ensure_ascii=False, separators=(',',':')).encode('utf-8')
        manifest = MapSampleManifest(region='Singapore',source_version=scope.release,source_url=scope.official_url,
            sha256=sha256(payload).hexdigest(),source_authorization_reference=scope.source_authorization_reference,
            regional_ranges_sha256=receipt,received_at=scope.received_at,synthetic=scope.synthetic,regional_group=group)
        _require_permission(app, scope)
        if worker_bound:
            with campaign.commit_fence():
                result = import_projection(app, payload, manifest)
        else:
            result = import_projection(app, payload, manifest)
        return result

    def commit_group(index, records, call_start):
        group = RegionalGroupReceipt(index=index, scope_sha256=scope.scope_hash,
            asset_scope_sha256=scope.model_copy(update={'etag':None}).scope_hash,
            permission_sha256=campaign.adapter.decision.permission_sha256, footer_sha256=campaign.observed_footer_sha256)
        result = import_records(records, campaign.snapshot()['state']['calls'][call_start:], group)
        campaign.checkpoint_committed_group(index, result)
        return result

    try:
        with RangeFile(http,scope.transport_asset) as stream:
            try:
                reader = pq.ParquetFile(stream, pre_buffer=False, memory_map=False, buffer_size=0,
                                        thrift_string_size_limit=4*MIB, thrift_container_size_limit=100_000)
            except (OSError, pa.ArrowException):
                raise PlacesSchemaError('parquet_footer_decode') from None
            with reader:
                _verify_schema(reader)
                permission=app.overture.permission
                columns=_regional_columns(reader,permission,
                    receipt=campaign.checkpoint_structure if worker_bound else None,
                    excluded_statistics_policy=excluded_statistics_policy,
                    unreviewed_metadata_policy=unreviewed_metadata_policy)
                if worker_bound and getattr(campaign, 'compact_projection', None) == 'arrow_dictionary':
                    binary_columns = [field.path for field in (reader.schema.column(i)
                                      for i in range(reader.metadata.num_columns))
                                      if field.path in columns and field.physical_type == 'BYTE_ARRAY']
                    # Reuse the fingerprinted footer and retain dictionaries in Arrow.
                    # The sparse RangeFile still admits only the selected chunks.
                    with pq.ParquetFile(stream,metadata=reader.metadata,read_dictionary=binary_columns,
                                        pre_buffer=False,buffer_size=0) as compact:
                        dictionaries = set(_dictionary_paths(compact.schema_arrow)) & set(binary_columns)
                        completed = committed_region_groups(app, scope.model_copy(update={'etag':None}).scope_hash, scope.scope_hash,
                            campaign.adapter.decision.permission_sha256, campaign.observed_footer_sha256
                        ) if commit_complete_groups else ()
                        records,statistics=_collect(compact,boundary,scope,limits,load_config(app.config_dir),permission,
                                                    columns=columns,remote=stream,dictionary_columns=dictionaries,
                                                    commit_group=commit_group if commit_complete_groups else None,
                                                    committed_groups=completed)
                else:
                    records,statistics=_collect(reader,boundary,scope,limits,load_config(app.config_dir),permission,
                                                columns=columns,remote=stream)
    except TrialError as exc:
        if worker_bound:
            raise
        raise LeadError('resource_limit' if exc.code in {'request_limit','row_group_too_large','scan_limit','byte_limit'}
                        else 'invalid_input') from None
    except LeadError:
        raise
    except (pa.ArrowException,AttributeError,TypeError,KeyError,ValueError,struct.error):
        raise LeadError('invalid_input') from None
    after=campaign.snapshot()['state']
    calls=after['calls'][len(before['calls']):]
    ranges=_complete_ranges(calls)
    received=after['bytes_received']-before['bytes_received']
    receipt=fingerprint(dict(scope=scope.scope_hash,ranges=ranges))
    if commit_complete_groups:
        result=dict(schema_version='lead-collection.v1',synthetic=scope.synthetic,regional_coverage='unknown',
            sales_eligibility_confirmed=False,received_bytes=statistics.get('committed_projection_bytes',0),
            processed_records=statistics.get('committed_records',0),
            outcomes=statistics.get('outcomes',{'new':0,'duplicate':0,'updated':0,'review':0}))
    else:
        result=import_records(records,calls)
    return dict(result,network_requests=0 if scope.synthetic else len(calls),controlled_range_requests=len(calls),
        partial='budget_stop' in statistics,
        observed_entity_bytes=received,actual_network_entity_bytes=0 if scope.synthetic else received,
        published_asset_bytes=scope.expected_size,projection_bytes=result['received_bytes'],regional_ranges_sha256=receipt,
        elapsed_seconds=perf_counter()-started,initial_rss_bytes=initial_rss,
        peak_sampled_rss_bytes=max(initial_rss,statistics.pop('peak_sampled_rss_bytes',0),process.memory_info().rss),
        statistics=statistics)


def _complete_ranges(calls):
    # These fingerprints attest only to the metered byte ranges actually received.
    ranges=[{'range':call['requested_range'],'response':call.get('response_fingerprint')} for call in calls]
    if not ranges or any(not item['response'] or item['response']['body_state']!='complete' for item in ranges):
        raise LeadError('invalid_input')
    return ranges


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
                records, statistics = _collect(reader, boundary, asset, limits, load_config(app.config_dir),app.overture.permission)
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
