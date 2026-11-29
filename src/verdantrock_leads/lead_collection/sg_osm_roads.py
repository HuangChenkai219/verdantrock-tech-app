"""Make a road-only Singapore basemap from the same verified BBBike PBF."""
import json
from heapq import heappush,heapreplace
from pathlib import Path

from ..multi_source.osm_local import (
    LocalError, _hash, checked_manifest, preflight, require_singapore_extract, supervised_pbf,
)
from ..search_planning.catalog import load_catalog
from ..search_planning.geography import load_boundary
from .osm_pbf import singapore_pbf_limits

ROAD_PRIORITY = {'motorway':4,'motorway_link':4,'trunk':3,'trunk_link':3,
    'primary':2,'primary_link':2,'secondary':1,'secondary_link':1}
SG_AREA = '5fc98424-0388-5a16-bba1-2b5dc04e5fb5'
MAX_LINES = 6500
MAX_VERTICES = 85000


def _roads(pipe, file, boundary_wkt, maximum):
    import osmium
    from shapely import wkt
    from shapely.geometry import LineString

    try:
        boundary = wkt.loads(boundary_wkt)
        retained, index, candidates = [], 0, 0
        processor = osmium.FileProcessor(file, osmium.osm.NODE | osmium.osm.WAY).with_locations()
        for index, obj in enumerate(processor, 1):
            if index > maximum:
                raise LocalError('sg_roads_scan_limit')
            if not obj.is_way():continue
            priority=ROAD_PRIORITY.get(obj.tags.get('highway'))
            if priority is None:continue
            if not 2 <= len(obj.nodes) <= 10000:
                continue
            # A missing node splits the way. Connecting the two surviving ends would invent a road.
            runs, points = [], []
            for ref in obj.nodes:
                if ref.location.valid():
                    points.append((ref.lon,ref.lat))
                elif points:
                    runs.append(points)
                    points = []
            if points:runs.append(points)
            for points in runs:
                if len(points)<2:continue
                geom=LineString(points).intersection(boundary).simplify(.000065)
                lines=[geom] if geom.geom_type=='LineString' else getattr(geom,'geoms',())
                for line in lines:
                    if line.geom_type!='LineString' or line.is_empty:continue
                    coords=[]
                    for x,y in line.coords:
                        coordinate=(round(x,5),round(y,5))
                        if not coords or coords[-1]!=coordinate:coords.append(coordinate)
                    if len(coords)<2:continue
                    candidates+=1
                    entry=(priority,line.length,candidates,coords)
                    if len(retained)<MAX_LINES:heappush(retained,entry)
                    elif entry>retained[0]:heapreplace(retained,entry)
        count, roads = 0, []
        for *_,coords in sorted(retained,reverse=True):
            if count+len(coords)<=MAX_VERTICES:
                count+=len(coords)
                roads.append(coords)
        if not roads:raise LocalError('sg_roads_no_geometry')
        pipe.send({'result':(roads,count,index,candidates)})
    except LocalError as error:
        pipe.send({'error':error.code})
    except Exception:
        pipe.send({'error':'sg_roads_parse_failed'})
    finally:
        pipe.close()


def road_layer(path, manifest, config_dir='config'):
    manifest=checked_manifest(manifest)
    require_singapore_extract(manifest)
    limits=singapore_pbf_limits(config_dir)
    if limits is None:raise LocalError('sg_pbf_config_missing')
    path=Path(path)
    if path.is_symlink() or path.stat().st_nlink!=1:raise LocalError('pbf_file_denied')
    stats=preflight(path,manifest,limits)
    if not stats['parser_available']:raise LocalError('local_dependency_missing')
    area=load_catalog(config_dir).area(SG_AREA)
    boundary=load_boundary(area).geometry
    lines,vertices,scanned,candidates=supervised_pbf(_roads,(str(path),boundary.wkt,limits.max_scan_elements),limits,stats)
    if _hash(path)!=manifest.sha256:raise LocalError('local_hash_mismatch')
    stats.update(roads=len(lines),vertices=vertices,scanned=scanned,in_scope_main_road_lines=candidates,
        display_subset=len(lines)<candidates,native_structure_checked=True)
    return dict(schema='sg-osm-roads.v1',source_sha256=manifest.sha256,source_url=manifest.source_url,
        source_version=manifest.data_version,synthetic=manifest.synthetic,license='ODbL-1.0',
        lines=lines),stats


def encoded_road_layer(layer):
    return json.dumps(layer,separators=(',',':'),ensure_ascii=True).encode('ascii')
