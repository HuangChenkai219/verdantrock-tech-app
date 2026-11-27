"""Bounded geographic discovery. Points never become fabricated city polygons."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import time
from urllib.parse import urlsplit,urljoin
import zipfile
import requests
from shapely.geometry import shape
from .catalog import Area, BoundaryMetadata, Catalog, normal, stable_id
from ..geo import Boundary

HOSTS={'www.geoboundaries.org','raw.githubusercontent.com','media.githubusercontent.com','github.com','download.geonames.org'}
LICENSES={
    'Creative Commons Attribution 4.0':'CC-BY-4.0','Creative Commons Attribution 4.0 International':'CC-BY-4.0',
    'CC BY 4.0':'CC-BY-4.0','CC-BY-4.0':'CC-BY-4.0',
    'Creative Commons Attribution 3.0':'CC-BY-3.0','CC BY 3.0':'CC-BY-3.0',
    'Open Data Commons Open Database License 1.0':'ODbL-1.0','ODbL-1.0':'ODbL-1.0',
    'Public Domain':'Public-Domain','Public-Domain':'Public-Domain'}


def download(url: str,max_mb: int=8,timeout: int=25) -> bytes:
    """No retries, arbitrary endpoints, query secrets or unlimited downloads."""
    from ..multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    session=requests.Session(); session.trust_env=False; start=time.monotonic()
    try:
        for _ in range(4):
            p=urlsplit(url)
            if p.scheme!='https' or p.hostname not in HOSTS or p.port not in {None,443} or p.username or p.password or p.query or p.fragment:
                raise ValueError('Unapproved geography URL')
            with session.get(url,timeout=timeout,stream=True,allow_redirects=False,headers={'User-Agent':'VerdantRockLeads/0.5 geographic configuration'}) as response:
                if response.status_code in {301,302,303,307,308}:
                    url=urljoin(url,response.headers.get('Location',''));continue
                if response.status_code!=200: raise ValueError('Geography HTTP error')
                content=bytearray()
                for chunk in response.iter_content(65536):
                    content.extend(chunk)
                    if len(content)>max_mb*1024*1024 or time.monotonic()-start>timeout*2:
                        raise ValueError('Geography resource limit')
                return bytes(content)
        raise ValueError('Geography redirect limit')
    except requests.RequestException:
        raise ValueError('Geography network error') from None
    finally: session.close()


def load_boundary(area: Area) -> Boundary:
    b=area.boundary
    if not b or not b.validated or b.currentness=='stale': raise ValueError('boundary_unavailable')
    if b.license not in set(LICENSES.values()): raise ValueError('boundary_license')
    path=Path(b.geometry_path)
    if not path.is_file() or path.stat().st_size>8*1024*1024: raise ValueError('boundary_cache_missing')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=b.geometry_sha256: raise ValueError('boundary_checksum')
    try: geometry=shape(json.loads(raw))
    except (ValueError,TypeError,KeyError): raise ValueError('boundary_format') from None
    if geometry.geom_type not in {'Polygon','MultiPolygon'} or not geometry.is_valid or geometry.is_empty:
        raise ValueError('boundary_geometry')
    w,s,e,n=geometry.bounds
    if not (-180<=w<e<=180 and -90<=s<n<=90) or tuple(b.bbox)!=(w,s,e,n): raise ValueError('boundary_bbox')
    return Boundary(geometry,b.source_url,b.license,b.source_id)


def attach_boundary(area: Area,metadata: dict,geojson: dict,directory: Path,*,feature_name: str | None=None,
                    expected_iso3: str | None=None,stale: bool=False) -> BoundaryMetadata:
    """Attach one sourced polygon; retain original license rather than overwrite as CC-BY."""
    iso3=metadata.get('boundaryISO','')
    if expected_iso3 is None:
        # The official layer's alpha-3 and requested country's alpha-2 are compared through the catalog.
        from .catalog import load_catalog
        expected_iso3=load_catalog(Path(__file__).resolve().parents[3]/'config').country(area.country_code).iso3
    if iso3!=expected_iso3: raise ValueError('Boundary country mismatch')
    if metadata.get('boundaryType')!=area.admin_level: raise ValueError('Boundary administrative level mismatch')
    license=LICENSES.get(metadata.get('boundaryLicense'))
    if not license: raise ValueError('Unreviewed boundary license')
    selected=[]
    targets={normal(x) for x in ([feature_name] if feature_name else [area.name,*area.aliases])}
    features=geojson.get('features',[])
    for f in features:
        props=f.get('properties') or {}
        names={normal(str(props.get(k,''))) for k in ('shapeName','shapeNameEn','name','ADM1_EN')}
        if names & targets or (area.admin_level=='ADM0' and len(features)==1): selected.append(f)
    if len(selected)!=1: raise ValueError('Boundary name ambiguous or missing')
    geometry=shape(selected[0]['geometry']); w,s,e,n=geometry.bounds
    if geometry.geom_type not in {'Polygon','MultiPolygon'} or not geometry.is_valid or geometry.is_empty or not (-180<=w<e<=180 and -90<=s<n<=90):
        raise ValueError('Invalid boundary geometry')
    for key in ('boundaryID','sourceDataUpdateDate','boundaryYearRepresented','buildDate'):
        if not metadata.get(key): raise ValueError('Incomplete boundary provenance')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(selected[0]['geometry'],separators=(',',':')).encode()
    digest=hashlib.sha256(raw).hexdigest();path=directory/f'{area.id}_{digest[:16]}.json'
    if not path.exists(): path.write_bytes(raw)
    b=BoundaryMetadata(source_url=f'https://www.geoboundaries.org/api/current/gbOpen/{iso3}/{area.admin_level}/',
        source_id=f"{metadata['boundaryID']}:{selected[0].get('properties',{}).get('shapeID',area.source_id)}",
        version=f"{metadata['boundaryID']}@{metadata['buildDate']}",license=license,
        source_license=metadata['boundaryLicense'],attribution='geoBoundaries; '+str(metadata.get('boundarySource','source in metadata')),
        updated_at=str(metadata['sourceDataUpdateDate']),represented_year=str(metadata['boundaryYearRepresented']),
        geometry_path=str(path),geometry_sha256=digest,bbox=geometry.bounds,validated=True,
        currentness='stale' if stale else 'source_snapshot')
    area.boundary=b;area.status='needs_configuration' if stale else 'configured'
    return b


def fetch_area_boundary(catalog: Catalog,area: Area,directory: Path,*,feature_name: str | None=None,stale: bool=False) -> BoundaryMetadata:
    if not area.admin_level: raise ValueError('Administrative level missing; a city point is not a boundary')
    iso=catalog.country(area.country_code).iso3
    metadata=json.loads(download(f'https://www.geoboundaries.org/api/current/gbOpen/{iso}/{area.admin_level}/',max_mb=1))
    if not isinstance(metadata,dict):raise ValueError('Geographic metadata format')
    url=metadata.get('simplifiedGeometryGeoJSON') or metadata.get('gjDownloadURL')
    if not url:raise ValueError('Boundary download URL missing')
    geo=json.loads(download(url,max_mb=8))
    return attach_boundary(area,metadata,geo,directory,feature_name=feature_name,expected_iso3=iso,stale=stale)


def parse_geonames(text: str,country_code: str,catalog: Catalog,*,max_areas: int=1000) -> dict:
    """Country extract: ADM1 + major cities/seats, with FIPS codes treated as source codes."""
    if not 1<=max_areas<=10000: raise ValueError('Geographic import record limit')
    catalog.country(country_code); source='https://download.geonames.org/export/dump/'+country_code+'.zip'
    rows=[];invalid=0;country_count=0
    for line in text.splitlines():
        values=line.split('\t')
        if len(values)!=19: invalid+=1;continue
        if values[8]!=country_code:continue
        country_count+=1
        if values[6]=='A' and values[7]=='ADM1':rows.append(values)
        elif values[6]=='P' and (values[7].startswith('PPLA') or values[7]=='PPLC' or (values[14].isdigit() and int(values[14])>=15000)):
            rows.append(values)
    admins={a.source_id:a.id for a in catalog.areas if a.country_code==country_code and a.kind=='admin'}
    out=[]
    for r in sorted(rows,key=lambda x:(x[6]!='A',x[0])):
        admin=r[6]=='A'; source_id=f'geonames-admin:{country_code}.{r[10]}' if admin else f'geonames:{r[0]}'
        if admin: admins[source_id]=stable_id('area',f'{country_code}:{source_id}')
        parent=None if admin else admins.get(f'geonames-admin:{country_code}.{r[10]}')
        if not admin and not parent and country_code!='SG':invalid+=1;continue
        kind='admin' if admin else ('city_state' if country_code=='SG' and r[7]=='PPLC' else 'city' if r[7] in {'PPLC','PPLA','PPLA2'} else 'populated_place')
        out.append(dict(country_code=country_code,source_id=source_id,name=r[1],kind=kind,feature_code=r[7],
            parent_id=parent,admin_level='ADM1' if admin else ('ADM0' if country_code=='SG' and r[7]=='PPLC' else None),
            aliases=list(dict.fromkeys(x for x in [r[2],*r[3].split(',')] if x.strip()))[:100],source_url=f'https://www.geonames.org/{r[0]}/',
            source_license='CC-BY-4.0',identity_verified=True,notes=f'GeoNames modification {r[18]}; point only; source {source}'))
    # Source IDs distinguish populated places. Ambiguous secondary aliases are withheld,
    # not treated as evidence for merging estates, towns or legal municipalities.
    from collections import defaultdict
    occurrences=defaultdict(set)
    for item in out:
        for alias in [item['name'],*item['aliases']]:
            occurrences[(item['parent_id'],item['kind'],normal(alias))].add(item['source_id'])
    ambiguous={key for key,ids in occurrences.items() if len(ids)>1}
    for item in out:
        withheld=[x for x in item['aliases'] if (item['parent_id'],item['kind'],normal(x)) in ambiguous and normal(x)!=normal(item['name'])]
        item['aliases']=[x for x in item['aliases'] if x not in withheld]
        if withheld:item['notes']+='; ambiguous secondary aliases withheld for review: '+', '.join(withheld)
    return {'areas':out[:max_areas],'eligible_total':len(out),'truncated':len(out)>max_areas,
        'country_source_rows':country_count,'invalid_or_missing_parent':invalid,'exhaustive_country_coverage':False,
        'source_url':source,'license':'CC-BY-4.0','attribution':'GeoNames','filter':'ADM1 and major populated places/seats, not all settlements',
        'ambiguous_aliases':[k[-1] for k in sorted(ambiguous,key=str)]}


def fetch_country_areas(catalog: Catalog,country: str,*,max_areas: int=1000) -> dict:
    code=catalog.country(country).code
    raw=download(f'https://download.geonames.org/export/dump/{code}.zip',max_mb=32)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        name=f'{code}.txt';info=archive.getinfo(name)
        if info.file_size>64*1024*1024: raise ValueError('Geographic expanded size limit')
        text=archive.read(name).decode('utf-8')
    return {**parse_geonames(text,code,catalog,max_areas=max_areas),'download_bytes':len(raw),
        'sha256':hashlib.sha256(raw).hexdigest(),'retrieved_at':datetime.now(timezone.utc).isoformat()}
