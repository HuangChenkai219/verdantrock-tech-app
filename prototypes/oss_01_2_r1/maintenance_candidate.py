"""Acquire one fixed same-line maintenance candidate; no production upgrade."""
import copy,hashlib,json,shutil
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename
from acquire import OUT,SCRATCH,fetch,info
j=info('duckdb','1.5.6');tags=list(sys_tags());rank={t:i for i,t in enumerate(tags)};choices=[]
for wheel in j['urls']:
 if wheel['filename'].endswith('.whl'):
  available=[rank[t] for t in parse_wheel_filename(wheel['filename'])[3] if t in rank]
  if available:choices.append((min(available),wheel))
wheel=min(choices,key=lambda p:p[0])[1]
path=fetch(wheel['url'],'wheel',limit=25*1024*1024)
assert hashlib.sha256(path.read_bytes()).hexdigest()==wheel['digests']['sha256']
shutil.copyfile(path,SCRATCH/'wheelhouse'/wheel['filename'])
closure=json.loads((OUT/'resolution.json').read_text(encoding='utf8'))['runtime']
old=closure['packages']['duckdb'];old.update(version='1.5.6',wheel=wheel,requires_python=j['info']['requires_python'],requires_dist=j['info'].get('requires_dist') or [],license_expression=j['info'].get('license_expression'),license=j['info'].get('license'),pypi_vulnerabilities=j.get('vulnerabilities',[]),upload_time=wheel['upload_time_iso_8601'])
(OUT/'maintenance-resolution.json').write_text(json.dumps(closure,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
lines=[f'{p["name"]}=={p["version"]} --hash=sha256:{p["wheel"]["digests"]["sha256"]}' for p in closure['packages'].values()]
(OUT/'maintenance-requirements.lock').write_text('\n'.join(sorted(lines))+'\n',encoding='utf8')
(OUT/'maintenance-pins.txt').write_text('\n'.join(sorted(p['name']+'=='+p['version'] for p in closure['packages'].values()))+'\n',encoding='utf8')
print(wheel['filename'],wheel['size'],wheel['digests']['sha256'])
