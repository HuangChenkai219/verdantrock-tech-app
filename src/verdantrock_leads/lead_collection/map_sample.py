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
from sqlalchemy import select

from ..b2b_sources.models import SafeModel
from ..models import SourceRecord, Company, BusinessLocation, MatchResult
from ..providers import adapt_overture
from ..storage import persist
from .bridges import session_at
from .errors import LeadError
from .trial_preparation import BBOX

MAX_BYTES = 1048576
MAX_RECORDS = 100
FIELDS = {'id','version','names','basic_category','taxonomy','sources','bbox','addresses','operating_status'}


class MapSampleManifest(SafeModel):
    provider: Literal['overture'] = 'overture'
    country_code: Literal['SG'] = 'SG'
    region: Literal['sg_west_tile8'] = 'sg_west_tile8'
    source_version: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_.-]+$')
    source_url: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    source_authorization_reference: str = Field(min_length=10,max_length=200,pattern=r'^[A-Za-z0-9:_ -]+$')
    received_at: datetime
    synthetic: bool

    @field_validator('source_url')
    @classmethod
    def official_asset(cls,value):
        parts=urlsplit(value)
        if (parts.scheme!='https' or parts.hostname!='overturemaps-us-west-2.s3.amazonaws.com'
            or parts.port not in {None,443} or parts.username or parts.password or parts.query or parts.fragment
            or '..' in parts.path or '%' in parts.path or not parts.path.endswith('.parquet')):
            raise ValueError('official_places_asset_required')
        return value


def import_sample(app, file: Path, manifest: MapSampleManifest):
    """Validate the entire <=1 MiB sample before one isolated transaction."""
    app.require_write()
    manifest=MapSampleManifest.model_validate(manifest.model_dump())
    permission=app.overture.permission
    prefix=f'/release/{manifest.source_version}/theme=places/type=place/'
    if (not urlsplit(manifest.source_url).path.startswith(prefix)
        or manifest.received_at>datetime.now(timezone.utc)
        or permission is None or permission.source_version!=manifest.source_version
        or permission.synthetic != manifest.synthetic):
        raise LeadError('rights_denied')
    with Path(file).open('rb') as stream:
        raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise LeadError('resource_limit')
    if sha256(raw).hexdigest()!=manifest.sha256:
        raise LeadError('invalid_input')
    data=json.loads(raw)
    if not isinstance(data,list) or len(data)>MAX_RECORDS:
        raise LeadError('resource_limit')
    records=[];seen=set()
    with session_at(app.database,write=True) as session:
        for item in data:
            if not isinstance(item,dict) or set(item)-FIELDS:
                raise LeadError('invalid_input')
            bbox=item.get('bbox') or {}
            if bbox.get('xmin')!=bbox.get('xmax') or bbox.get('ymin')!=bbox.get('ymax'):
                raise LeadError('invalid_input')
            record=adapt_overture(item,manifest.source_version,'SG',manifest.region)
            w,s,e,n=BBOX
            addresses=item.get('addresses') or []
            if (record is None or not w<=record.longitude<=e or not s<=record.latitude<=n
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
                receipt=json.dumps(dict(sample_sha256=manifest.sha256,asset_url=manifest.source_url,
                    source_authorization_reference=manifest.source_authorization_reference,
                    received_at=manifest.received_at.isoformat(),synthetic=manifest.synthetic,
                    provenance='operator_declared_asset_not_independently_verified'),sort_keys=True)
                outcomes[persist(session,record,MatchResult(match_score=0,status='review',evidence=[receipt]),
                    field_policies=app.overture.policies)]+=1
                session.flush()
    return dict(schema_version='lead-collection.v1',network_requests=0,synthetic=manifest.synthetic,
        received_bytes=len(raw),processed_records=len(records),outcomes=outcomes,partial=False,
        regional_coverage='unknown',provenance='operator_declared_asset_not_independently_verified',
        sales_eligibility_confirmed=False)
