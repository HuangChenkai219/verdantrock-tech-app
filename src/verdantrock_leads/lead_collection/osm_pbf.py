"""Trusted host file projection to the existing ODbL package protocol. No HTTP.

File provenance is reviewer-declared, not inferred from a filename/hash. The
reviewed package policy and independent publication remain mandatory.
"""
from datetime import datetime,timezone
import json
from pathlib import Path
from urllib.parse import urlsplit
from ..multi_source.osm_local import LocalOSMSource,SingaporePbfLimits,checked_manifest
from ..multi_source.types import SearchRequest
from . import osm_package
from .osm_package import singapore_pbf_review_scope,trial_scope,TAGS


def singapore_pbf_limits(config_dir):
    from yaml import safe_load
    file=Path(config_dir)/'osm_singapore_pbf.yaml'
    if not file.is_file():return None
    values=safe_load(file.read_text(encoding='utf-8'))
    if not isinstance(values,dict) or set(values)!={'max_file_mib','max_scan_elements','max_seconds','max_rss_mib'}:
        raise ValueError('sg_pbf_config_invalid')
    return SingaporePbfLimits(max_file_mb=values['max_file_mib'],max_scan_elements=values['max_scan_elements'],
        max_seconds=values['max_seconds'],max_rss_mb=values['max_rss_mib'])


def published_singapore_pbf(url):
    source=urlsplit(url)
    return (source.hostname in {'download.bbbike.org','download2.bbbike.org'} and source.port in {None,443}
            and source.path=='/osm/bbbike/Singapore/Singapore.osm.pbf')


def project_pbf(path,manifest,*,config_dir='config',company_names=(),target_industries=False,statistics=None):
    manifest=checked_manifest(manifest);u=urlsplit(manifest.source_url)
    if manifest.country_codes!=['SG'] or u.hostname not in {'download.bbbike.org','download2.bbbike.org','extract.bbbike.org'}:
        raise ValueError('pbf_sg_provenance_required')
    path=Path(path)
    if path.is_symlink() or path.stat().st_nlink!=1:raise ValueError('pbf_file_denied')
    reviewed_scope=bool(company_names or target_industries)
    if reviewed_scope and (manifest.synthetic or not published_singapore_pbf(manifest.source_url)):
        raise ValueError('sg_pbf_review_provenance_required')
    scope=(singapore_pbf_review_scope if reviewed_scope else trial_scope)(config_dir)
    from ..search_planning.catalog import load_catalog
    from ..search_planning.geography import load_boundary
    area=load_catalog(config_dir).area('5fc98424-0388-5a16-bba1-2b5dc04e5fb5')
    limits=singapore_pbf_limits(config_dir) if published_singapore_pbf(manifest.source_url) and not manifest.synthetic else None
    source=LocalOSMSource(options=dict(path=str(path),manifest=manifest.model_dump(mode='json'),
        tag_config=str(Path(config_dir)/'osm_tags.yaml'),boundary_wkt=load_boundary(area).geometry.wkt),
        singapore_limits=limits,company_names=company_names,target_industries=target_industries)
    request=SearchRequest(country_code='SG',region=scope['region'],bbox=scope['bbox'],queries=['configured tags'],max_records=50 if target_industries else 20,max_pages=1)
    batch=source.search(request)
    if statistics is not None:
        statistics.update(source.statistics,returned=batch.returned,exhaustive=batch.exhaustive,truncated=batch.truncated)
    bounded_sample=target_industries and (not batch.truncated or source.statistics.get('max_records_reached'))
    if not batch.exhaustive and not bounded_sample:
        raise ValueError('pbf_incomplete_or_limit')
    fields=osm_package.SG_REVIEW_TAGS if target_industries else TAGS
    elements=[]
    for c in batch.candidates:
        meta=c.metadata;kind,identity=c.source_record_id.split('/')
        row=dict(type=kind,id=int(identity),version=meta['object_version'],timestamp=meta['timestamp'],
            tags={k:v for k,v in meta['tags'].items() if k in fields})
        if kind=='node':row.update(lat=c.latitude,lon=c.longitude)
        else:row['center']=dict(lat=c.latitude,lon=c.longitude)
        elements.append(row)
    data=dict(synthetic=manifest.synthetic,osm3s=dict(timestamp_osm_base=manifest.downloaded_at.isoformat()),elements=elements,
        capture=dict(projection='d13.pbf.v1',file_sha256=manifest.sha256,source_url=manifest.source_url,
            file_bytes=source.statistics['file_bytes'],extract_version=manifest.data_version,
            downloaded_at=manifest.downloaded_at.isoformat(),license='ODbL-1.0',attribution=manifest.attribution,
            coordinate_kind='in_scope_geometry_representative_point',provenance='reviewer_declared_hash_checked'))
    if reviewed_scope:
        data['capture'].update(selection='industry_sample' if target_industries else 'existing_registry_names',
            incomplete=not batch.exhaustive)
    output=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    if len(output)>1048576:raise ValueError('pbf_projection_limit')
    return output


def validate_pbf_evidence(capture,base,*,config_dir='config'):
    from .osm_package import date
    keys={'projection','file_sha256','source_url','file_bytes','extract_version','downloaded_at','license','attribution','coordinate_kind','provenance'}
    if (set(capture) not in (keys,keys|{'selection','incomplete'})
        or capture['projection']!='d13.pbf.v1' or capture['license']!='ODbL-1.0'
        or capture['coordinate_kind']!='in_scope_geometry_representative_point'
        or capture['provenance']!='reviewer_declared_hash_checked'):raise ValueError('pbf_capture_evidence_required')
    import re
    if 'selection' in capture and (capture['selection'] not in {'existing_registry_names','industry_sample'}
        or type(capture['incomplete']) is not bool):raise ValueError('pbf_selection_evidence_required')
    if not isinstance(capture['file_sha256'],str) or not re.fullmatch('[a-f0-9]{64}',capture['file_sha256']):raise ValueError('pbf_hash_required')
    u=urlsplit(capture['source_url'])
    if (u.scheme!='https' or u.hostname not in {'download.bbbike.org','download2.bbbike.org','extract.bbbike.org'}
        or u.username or u.password or u.query or u.fragment or not capture['extract_version'] or not capture['attribution']
        or date(capture['downloaded_at'])!=base):raise ValueError('pbf_provenance_required')
    limits=singapore_pbf_limits(config_dir) if published_singapore_pbf(capture['source_url']) else None
    maximum=limits.max_file_mb if limits else 32
    if type(capture['file_bytes']) is not int or not 0<capture['file_bytes']<=maximum*1024*1024:
        raise ValueError('pbf_file_limit')
