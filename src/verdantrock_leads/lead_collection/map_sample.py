"""Bounded, offline compatibility ingress. Reuses adapt_overture and persist.

The manifest is an operator provenance declaration, not independent proof that a
file was fetched from its declared URL. This module never fetches or authorizes it.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from sqlalchemy import select, text

from ..b2b_sources.models import SafeModel
from ..models import SourceRecord, Company, BusinessLocation, MatchResult
from ..multi_source.overture_controlled.local_locator import AWS_PLACES_HOSTS
from ..providers import adapt_overture
from ..storage import persist
from .bridges import session_at
from .errors import LeadError
from .trial_preparation import BBOX

MAX_BYTES = 1048576
MAX_RECORDS = 100
FIELDS = {'id','version','names','basic_category','taxonomy','sources','bbox','addresses','operating_status'}


class RegionalGroupReceipt(SafeModel):
    asset_scope_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    scope_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    permission_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    footer_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    index: int = Field(ge=0)


class MapSampleManifest(SafeModel):
    provider: Literal['overture'] = 'overture'
    country_code: Literal['SG'] = 'SG'
    region: Literal['sg_west_tile8', 'Singapore'] = 'sg_west_tile8'
    source_version: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_.-]+$')
    source_url: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    source_authorization_reference: str = Field(min_length=10,max_length=200,pattern=r'^[A-Za-z0-9:_ -]+$')
    regional_artifact_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    regional_ranges_sha256: str | None = Field(default=None,pattern=r'^[a-f0-9]{64}$')
    regional_group: RegionalGroupReceipt | None = None
    received_at: datetime
    synthetic: bool

    @field_validator('source_url')
    @classmethod
    def official_asset(cls,value):
        parts=urlsplit(value)
        if (parts.scheme!='https' or parts.hostname not in AWS_PLACES_HOSTS
            or parts.port not in {None,443} or parts.username or parts.password or parts.query or parts.fragment
            or '..' in parts.path or '%' in parts.path or not parts.path.endswith('.parquet')):
            raise ValueError('official_places_asset_required')
        return value


def import_sample(app, file: Path, manifest: MapSampleManifest):
    """Validate the entire <=1 MiB sample before one isolated transaction."""
    app.require_write()
    manifest = verified_manifest(app, manifest)
    if manifest.region != 'sg_west_tile8' or manifest.regional_artifact_sha256 is not None or manifest.regional_ranges_sha256 is not None:
        raise LeadError('rights_denied')
    with Path(file).open('rb') as stream:
        raw=stream.read(MAX_BYTES+1)
    return import_projection(app, raw, manifest)


def singapore_boundary(config_dir):
    from ..search_planning.catalog import load_catalog
    from ..search_planning.geography import load_boundary

    area = load_catalog(config_dir).area('5fc98424-0388-5a16-bba1-2b5dc04e5fb5')
    return load_boundary(area).geometry


def verified_manifest(app, manifest: MapSampleManifest):
    manifest=MapSampleManifest.model_validate(manifest.model_dump())
    permission=app.overture.permission
    prefix=f'/release/{manifest.source_version}/theme=places/type=place/'
    if (not urlsplit(manifest.source_url).path.startswith(prefix)
        or manifest.received_at>datetime.now(timezone.utc)
        or permission is None or permission.source_version!=manifest.source_version
        or permission.synthetic != manifest.synthetic):
        raise LeadError('rights_denied')
    return manifest


def committed_region_groups(app, asset_scope_sha256, scope_sha256, permission_sha256, footer_sha256):
    key = dict(asset_scope_sha256=asset_scope_sha256, scope_sha256=scope_sha256,
               permission_sha256=permission_sha256, footer_sha256=footer_sha256)
    with session_at(app.database) as session:
        tables = set(session.scalars(text("SELECT name FROM sqlite_master WHERE type='table' AND name IN "
                                         "('overture_group_assets','overture_group_receipts')")))
        if 'overture_group_assets' in tables:
            previous = session.execute(text('''SELECT scope_sha256,footer_sha256 FROM overture_group_assets
                WHERE asset_scope_sha256=:asset_scope_sha256 AND permission_sha256=:permission_sha256'''), key).first()
            if previous is not None and tuple(previous) != (scope_sha256, footer_sha256):
                raise LeadError('source_version_changed')
        if 'overture_group_receipts' not in tables:
            return []
        groups = session.execute(text('''SELECT group_index,footer_sha256 FROM overture_group_receipts
            WHERE scope_sha256=:scope_sha256 AND permission_sha256=:permission_sha256 ORDER BY group_index'''), key)
        completed = []
        for index, previous_footer in groups:
            if previous_footer != footer_sha256:
                raise LeadError('source_version_changed')
            completed.append(index)
        return completed


def import_projection(app, raw: bytes, manifest: MapSampleManifest):
    """Validate the bounded place projection and reuse the isolated import transaction."""
    app.require_write()
    manifest = verified_manifest(app, manifest)
    if len(raw)>MAX_BYTES:
        raise LeadError('resource_limit')
    if sha256(raw).hexdigest()!=manifest.sha256:
        raise LeadError('invalid_input')
    data=json.loads(raw)
    if not isinstance(data,list) or len(data)>MAX_RECORDS:
        raise LeadError('resource_limit')
    receipts = sum(value is not None for value in (manifest.regional_artifact_sha256,manifest.regional_ranges_sha256))
    if receipts != int(manifest.region == 'Singapore'):
        raise LeadError('invalid_input')
    group = manifest.regional_group
    if group and (manifest.region != 'Singapore' or not manifest.regional_ranges_sha256):
        raise LeadError('invalid_input')
    records=[];seen=set()
    boundary = singapore_boundary(app.config_dir) if manifest.region == 'Singapore' else None
    if boundary is not None:
        from shapely.geometry import Point
    with session_at(app.database,write=True) as session:
        for item in data:
            if not isinstance(item,dict) or set(item)-FIELDS:
                raise LeadError('invalid_input')
            bbox=item.get('bbox') or {}
            if bbox.get('xmin')!=bbox.get('xmax') or bbox.get('ymin')!=bbox.get('ymax'):
                raise LeadError('invalid_input')
            record=adapt_overture(item,manifest.source_version,'SG',manifest.region)
            w,s,e,n=boundary.bounds if boundary is not None else BBOX
            addresses=item.get('addresses') or []
            if (record is None or not w<=record.longitude<=e or not s<=record.latitude<=n
                or boundary is not None and not boundary.covers(Point(record.longitude, record.latitude))
                or not addresses or addresses[0].get('country')!='SG'
                or record.source_record_id in seen or len(record.source_record_id)>200
                or len(record.company_name)>500 or len(record.address or '')>1000):
                raise LeadError('invalid_input')
            seen.add(record.source_record_id)
            # Reuse the bridge's complete grant/provenance projection before any write.
            stamp=datetime.now(timezone.utc)
            source=SourceRecord(source_provider='overture',source_record_id=record.source_record_id,
                source_version=record.source_version,source_license=record.source_license,source_url=record.source_url,
                source_metadata_json=json.dumps(record.source_metadata),extracted_at=stamp,basic_category=record.basic_category,
                company_id='validation-only')
            company=Company(internal_id='validation-only',company_name=record.company_name,country_code='SG',updated_at=stamp)
            location=BusinessLocation(company_id='validation-only',address=record.address,latitude=record.latitude,
                longitude=record.longitude,region=record.region)
            projected=app.overture.preview(source,company,location)
            required=['map_review:company_name','map_review:geometry']
            if record.address:
                required.append('map_review:address')
            if record.basic_category:
                required.append('map_review:industry')
            if not set(required)<=set(projected.permitted_destinations):
                raise LeadError('rights_denied')
            records.append(record)
        if group:
            # The no-content receipt and all admitted places share one write transaction.
            session.execute(text('''CREATE TABLE IF NOT EXISTS overture_group_assets (
                asset_scope_sha256 TEXT NOT NULL, permission_sha256 TEXT NOT NULL,
                scope_sha256 TEXT NOT NULL, footer_sha256 TEXT NOT NULL,
                PRIMARY KEY (asset_scope_sha256, permission_sha256))'''))
            session.execute(text('''CREATE TABLE IF NOT EXISTS overture_group_receipts (
                scope_sha256 TEXT NOT NULL, permission_sha256 TEXT NOT NULL, footer_sha256 TEXT NOT NULL,
                group_index INTEGER NOT NULL, projection_sha256 TEXT NOT NULL, ranges_sha256 TEXT NOT NULL,
                observed_records INTEGER NOT NULL, committed_at TEXT NOT NULL,
                PRIMARY KEY (scope_sha256, permission_sha256, footer_sha256, group_index))'''))
            key = group.model_dump()
            session.execute(text('''INSERT OR IGNORE INTO overture_group_assets VALUES
                (:asset_scope_sha256, :permission_sha256, :scope_sha256, :footer_sha256)'''), key)
            previous = session.execute(text('''SELECT scope_sha256,footer_sha256 FROM overture_group_assets
                WHERE asset_scope_sha256=:asset_scope_sha256 AND permission_sha256=:permission_sha256'''), key).one()
            if tuple(previous) != (group.scope_sha256, group.footer_sha256):
                raise LeadError('source_version_changed')
            existing = session.scalar(text('''SELECT projection_sha256 FROM overture_group_receipts
                WHERE scope_sha256=:scope_sha256 AND permission_sha256=:permission_sha256
                  AND footer_sha256=:footer_sha256 AND group_index=:index'''), key)
            if existing is not None and existing != manifest.sha256:
                raise LeadError('source_version_changed')
            session.execute(text('''INSERT OR IGNORE INTO overture_group_receipts VALUES
                (:scope_sha256, :permission_sha256, :footer_sha256, :index, :projection_sha256,
                 :ranges_sha256, :observed_records, :committed_at)'''),
                dict(key, projection_sha256=manifest.sha256, ranges_sha256=manifest.regional_ranges_sha256,
                     observed_records=len(records), committed_at=datetime.now(timezone.utc).isoformat()))
        outcomes={'new':0,'duplicate':0,'updated':0,'review':0}
        for record in records:
            old=session.scalar(select(SourceRecord).where(SourceRecord.source_provider=='overture',
                SourceRecord.source_record_id==record.source_record_id))
            if old is not None:
                company=session.get(Company,old.company_id);location=session.get(BusinessLocation,old.location_id)
                if (old.source_version != record.source_version or company.company_name != record.company_name
                    or company.country_code!='SG' or location.address!=record.address
                    or (location.latitude,location.longitude)!=(record.latitude,record.longitude)
                    or old.basic_category!=record.basic_category
                    or json.loads(old.source_metadata_json or '[]')!=record.source_metadata
                    or json.loads(old.taxonomy_json or '[]')!=record.taxonomy):
                    raise LeadError('source_version_changed')
                outcomes['duplicate']+=1
            else:
                receipt=dict(sample_sha256=manifest.sha256,asset_url=manifest.source_url,
                    source_authorization_reference=manifest.source_authorization_reference,
                    received_at=manifest.received_at.isoformat(),synthetic=manifest.synthetic,
                    provenance='operator_declared_asset_not_independently_verified')
                if manifest.regional_artifact_sha256 is not None:
                    receipt['regional_artifact_sha256'] = manifest.regional_artifact_sha256
                if manifest.regional_ranges_sha256 is not None:
                    receipt['regional_ranges_sha256'] = manifest.regional_ranges_sha256
                outcomes[persist(session,record,MatchResult(match_score=0,status='review',
                    evidence=[json.dumps(receipt,sort_keys=True)]),field_policies=app.overture.policies,
                    allow_merge=boundary is None)]+=1
                session.flush()
    return dict(schema_version='lead-collection.v1',network_requests=0,synthetic=manifest.synthetic,
        received_bytes=len(raw),processed_records=len(records),outcomes=outcomes,partial=False,
        regional_coverage='unknown',provenance='operator_declared_asset_not_independently_verified',
        sales_eligibility_confirmed=False)
