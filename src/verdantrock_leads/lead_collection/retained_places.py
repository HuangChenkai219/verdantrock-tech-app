"""Read-only real legacy Places -> existing Provider protocol, pending admission.

The original source observation and later legacy container fields are distinct.
These DTOs confer no field/display/storage/association permission. No transport,
grant issuer, persistence engine or renderer path input lives here.
"""
from datetime import datetime,timezone
from pathlib import Path
import json,sqlite3,re

from ..multi_source.types import Candidate
from .provider_protocol import ProviderRecord,ProviderBatch,SourceRights
from .contracts import stable_id,fingerprint


def stamp(value):
    if not isinstance(value,str):raise ValueError('observation_time_unknown')
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d


def read(path):
    path=Path(path)
    if path.is_symlink():raise ValueError('retained_database_invalid')
    path=path.resolve()
    if not path.is_file() or path.stat().st_nlink!=1:raise ValueError('retained_database_invalid')
    c=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');return c


class RetainedPlaces:
    def __init__(self,database,osm_database):
        self.database=Path(database);self.osm_database=Path(osm_database)

    def _rows(self,provider):
        if provider=='osm':
            with read(self.osm_database) as c:
                size,count=c.execute('SELECT coalesce(sum(n),0),count(*) FROM (SELECT length(CAST(content_json AS BLOB)) AS n FROM osm_records LIMIT 1001)').fetchone()
                if size>2097152:raise ValueError('byte_limit')
                if count>1000:raise ValueError('retained_catalog_limit')
                rows=c.execute('SELECT source_record_id,content_json FROM osm_records ORDER BY source_record_id LIMIT 1001').fetchall()
            if len(rows)>1000:raise ValueError('retained_catalog_limit')
            result=[]
            for row in rows:
                place=Candidate.model_validate_json(row['content_json'])
                if place.source_provider!='osm' or place.source_record_id!=row['source_record_id'] or place.source_license!='ODbL-1.0' or place.metadata.get('synthetic'):raise ValueError('retained_origin_invalid')
                if not place.source_version.isascii() or not place.source_version.isdecimal():raise ValueError('source_version_unknown')
                observed=stamp(place.metadata.get('timestamp'))
                result.append((place,observed,['business_admission_missing','odbl_partition_only'],dict(origin='original_odbl_record',content_hash=fingerprint(place.model_dump(mode='json')))))
            return result
        if provider!='overture':raise ValueError('provider_not_admitted')
        with read(self.database) as c:
            size,count=c.execute("""SELECT coalesce(sum(n),0),count(*) FROM (SELECT
                length(CAST(s.source_metadata_json AS BLOB))+length(CAST(s.evidence_json AS BLOB))+
                length(CAST(c.company_name AS BLOB))+coalesce(length(CAST(l.address AS BLOB)),0) AS n
                FROM source_records s JOIN companies c ON c.internal_id=s.company_id JOIN business_locations l ON l.id=s.location_id
                WHERE s.source_provider='overture' LIMIT 1001)""").fetchone()
            if size>2097152:raise ValueError('byte_limit')
            if count>1000:raise ValueError('retained_catalog_limit')
            rows=c.execute("""SELECT s.*,c.company_name,c.country_code,c.updated_at AS company_updated,l.address,l.latitude,l.longitude,l.region,
                (SELECT count(*) FROM source_records x WHERE x.company_id=s.company_id) AS source_count
                FROM source_records s JOIN companies c ON c.internal_id=s.company_id JOIN business_locations l ON l.id=s.location_id
                WHERE s.source_provider='overture' ORDER BY s.source_record_id LIMIT 1001""").fetchall()
        if len(rows)>1000:raise ValueError('retained_catalog_limit')
        result=[]
        for r in rows:
            version=r['source_version']
            if not version or version in {'live','unknown'}:raise ValueError('source_version_unknown')
            metadata=json.loads(r['source_metadata_json']);evidence=json.loads(r['evidence_json'])
            if not isinstance(metadata,list) or not isinstance(evidence,list):raise ValueError('retained_evidence_invalid')
            if any(isinstance(x,dict) and x.get('synthetic') for x in metadata):raise ValueError('retained_origin_invalid')
            for note in evidence:
                try:v=json.loads(note) if isinstance(note,str) else note
                except ValueError:v=None
                if isinstance(v,dict) and v.get('synthetic'):raise ValueError('retained_origin_invalid')
            observed=stamp(r['extracted_at']);flags=['business_admission_missing','legal_entity_unknown','factory_unknown']
            if stamp(r['company_updated'])>observed:flags.append('field_version_binding_unverified')
            if r['source_count']!=1:flags.append('legacy_multiple_sources_unattributed_fields')
            if not metadata or any(not isinstance(x,dict) or x.get('license')!=r['source_license'] for x in metadata):flags.append('per_record_license_conflict')
            place=Candidate(source_provider='overture',source_record_id=r['source_record_id'],source_version=version,
                source_license=r['source_license'],source_url=r['source_url'],country_code=r['country_code'],region=r['region'],
                company_name=r['company_name'],address=r['address'],latitude=r['latitude'],longitude=r['longitude'],
                basic_category=r['basic_category'],metadata=dict(original_sources=metadata,original_evidence=evidence,
                    field_binding='unverified_legacy_container',company_updated_at=r['company_updated']))
            result.append((place,observed,flags,dict(origin='original_legacy_source_record',content_hash=fingerprint(dict(row=dict(r),evidence=evidence)))))
        return result

    def batch(self,provider,*,country_code,max_records=100,max_bytes=2097152):
        if not re.fullmatch('[A-Z]{2}',country_code) or not 1<=max_records<=1000 or not 1024<=max_bytes<=2097152:raise ValueError('retained_scope_invalid')
        rows=self._rows(provider);chosen=[r for r in rows if r[0].country_code==country_code]
        if len(chosen)>max_records:raise ValueError('record_limit')
        records=[]
        for place,observed,flags,evidence in chosen:
            records.append(ProviderRecord(id=stable_id('retained-place',provider,place.source_record_id,place.source_version),
                provider=provider,source_record_id=place.source_record_id,source_version=place.source_version,observed_at=observed,
                country_code=place.country_code,region=place.region or '',industry=place.basic_category or 'unknown',kind='map_place',
                source_url=place.source_url or '',fields={},geometry=None,synthetic=False,retained_place=place,
                rights=SourceRights(source_license=place.source_license or 'unknown',license_url='https://www.openstreetmap.org/copyright' if provider=='osm' else 'https://docs.overturemaps.org/attribution/',
                    attribution='OpenStreetMap contributors / ODbL' if provider=='osm' else 'Overture / original per-record metadata; not a grant',
                    storage_partition='odbl' if provider=='osm' else 'overture',scope='retained_local_pending_admission'),
                evidence_reference='retained-place:'+evidence['content_hash'],quality_flags=flags))
        raw=[r.model_dump(mode='json') for r in records];size=len(json.dumps(raw).encode())
        if size>max_bytes:raise ValueError('byte_limit')
        digest=fingerprint(raw)
        return ProviderBatch(query_id=stable_id('retained-place-query',provider,country_code,digest),provider=provider,
            fixture_id='retained-place:'+digest,records=records,scanned=len(rows),duplicates=0,rejected=len(rows)-len(chosen),
            bytes_read=size,strategy='retained_place_snapshot',synthetic=False)

    def summary(self,*,country_code):
        if not re.fullmatch('[A-Z]{2}',country_code):raise ValueError('retained_scope_invalid')
        # HTTP summary deliberately contains no counts, names, coordinates, tags
        # or matching signals derived from unlicensed ODbL/legacy fields.
        return dict(country_code=country_code,business_admission=False,network_requests=0,new_collection=False,
            providers=[dict(provider=p,adapter='retained_place_snapshot',origin='historical_real_local',
                retained_count=None,allowed_fields=[],worker_executable=False,status='blocked',
                reasons=['current_business_admission_missing','http_projection_not_authorized']+(['odbl_partition_only'] if p=='osm' else ['legacy_field_version_requires_verification'])) for p in ('overture','osm')])
