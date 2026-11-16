"""Inspect bounded public sample candidates; no company/lead query."""
import json,xml.etree.ElementTree as ET
from urllib.parse import quote
from acquire import fetch,OUT
catalog=json.loads(fetch('https://stac.overturemaps.org/catalog.json').read_bytes())
print('latest',catalog.get('latest'),flush=True)
release=catalog.get('latest')
assert release and '/' not in release
url='https://overturemaps-us-west-2.s3.amazonaws.com/?list-type=2&max-keys=8&prefix='+quote(f'release/{release}/theme=divisions/type=division/',safe='')
tree=ET.fromstring(fetch(url).read_bytes());ns={'s':'http://s3.amazonaws.com/doc/2006-03-01/'}
objects=[{'key':e.findtext('s:Key',namespaces=ns),'size':int(e.findtext('s:Size',namespaces=ns))} for e in tree.findall('s:Contents',ns)]
license_file=fetch('https://docs.overturemaps.org/attribution/',limit=2*1024*1024)
record={'release':release,'objects':objects,'attribution_url':'https://docs.overturemaps.org/attribution/#divisions','attribution_sha256':__import__('hashlib').sha256(license_file.read_bytes()).hexdigest(),
 'license':'ODbL-1.0','attribution':'© OpenStreetMap contributors, Overture Maps Foundation; geoBoundaries, Esri Community Maps and LINZ attribution where applicable. See original attribution source.',
 'purpose':'Offline general GeoParquet compatibility only, no lead collection or business admission'}
(OUT/'sample-candidates.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps(record,ensure_ascii=False,indent=2))
