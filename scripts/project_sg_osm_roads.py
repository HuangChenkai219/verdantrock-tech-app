"""Rebuild the local Singapore road layer from a previously verified PBF."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from verdantrock_leads.lead_collection.sg_osm_roads import encoded_road_layer, road_layer

ROOT=Path(__file__).resolve().parents[1]
URL='https://download.bbbike.org/osm/bbbike/Singapore/Singapore.osm.pbf'


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('pbf',type=Path)
    parser.add_argument('sha256',help='SHA-256 recorded after verification against the published source checksum')
    parser.add_argument('version',help='Version or last-modified value recorded on receipt')
    args=parser.parse_args()
    if args.pbf.is_symlink():parser.error('The PBF must be a regular local file.')
    manifest=dict(source_url=URL,license='ODbL-1.0',attribution='© OpenStreetMap contributors; BBBike',
        downloaded_at=datetime.now(timezone.utc),data_version=args.version,
        sha256=args.sha256,country_codes=['SG'],synthetic=False)
    layer,stats=road_layer(args.pbf,manifest,ROOT/'config')
    data=encoded_road_layer(layer)
    if len(data)>3*1024*1024:raise ValueError('sg_roads_asset_limit')
    target=ROOT/'data/geography/sg-osm-roads.json'
    temporary=target.with_suffix('.part')
    with temporary.open('xb') as output:
        output.write(data)
    temporary.replace(target)
    print(json.dumps(dict(roads=stats['roads'],vertices=stats['vertices'],bytes=len(data),
        sha256=sha256(data).hexdigest(),source_sha256=args.sha256,display_subset=stats['display_subset'])))

if __name__=='__main__':main()
