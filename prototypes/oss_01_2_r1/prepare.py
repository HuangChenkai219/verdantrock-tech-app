"""Pin and acquire a Windows cp314 wheel closure from official PyPI metadata."""
import hashlib,json,shutil,sys
from collections import deque
from pathlib import Path
from packaging.requirements import Requirement
from packaging.tags import sys_tags
from packaging.utils import canonicalize_name,parse_wheel_filename
from acquire import ROOT,OUT,SCRATCH,fetch,info

FIXED={'overturemaps':'2.1.1','duckdb':'1.5.3','pyarrow':'23.0.1','numpy':'2.5.3','shapely':'2.2.0','pip-audit':'2.10.1','orjson':'3.13.0'}
TAGS=list(sys_tags());RANK={tag:i for i,tag in enumerate(TAGS)}

def closure(roots):
    queue=deque((Requirement(r),'root') for r in roots);selected={};extras={};edges=[]
    while queue:
        requirement,parent=queue.popleft();name=canonicalize_name(requirement.name)
        if requirement.marker and not any(requirement.marker.evaluate({'extra':extra}) for extra in ['']):continue
        if name not in selected:
            j=info(name,FIXED.get(name));version=j['info']['version']
            choices=[]
            for value in j['urls']:
                if not value['filename'].endswith('.whl') or value.get('yanked'):continue
                _,_,_,tags=parse_wheel_filename(value['filename'])
                ranks=[RANK[t] for t in tags if t in RANK]
                if ranks:choices.append((min(ranks),value))
            if not choices:raise RuntimeError('no_compatible_official_wheel:'+name+'=='+version)
            wheel=min(choices,key=lambda x:x[0])[1]
            selected[name]={'name':name,'version':version,'requires_python':j['info'].get('requires_python'),
                'license_expression':j['info'].get('license_expression'),'license':j['info'].get('license'),
                'requires_dist':j['info'].get('requires_dist') or [],'project_urls':j['info'].get('project_urls'),
                'pypi_vulnerabilities':j.get('vulnerabilities',[]),'wheel':wheel,'upload_time':wheel.get('upload_time_iso_8601')}
        item=selected[name]
        if requirement.specifier and item['version'] not in requirement.specifier:
            raise RuntimeError(f'pin_conflict:{parent}:{requirement}:selected={item["version"]}')
        edges.append({'from':parent,'to':name,'requirement':str(requirement)})
        current=extras.setdefault(name,set());new=set(requirement.extras)|{''}
        if new<=current:continue
        current.update(new)
        for raw in item['requires_dist']:
            child=Requirement(raw)
            if child.marker and not any(child.marker.evaluate({'extra':e}) for e in current):continue
            # Marker already evaluated with the parent's requested extra.
            child.marker=None;queue.append((child,name))
    return {'packages':selected,'edges':edges,'requested_extras':{k:sorted(v-{''}) for k,v in extras.items()}}

def main():
    result={key:closure(roots) for key,roots in {'runtime':['overturemaps==2.1.1','duckdb==1.5.3','pyarrow==23.0.1'],
          'scanner':['pip-audit==2.10.1']}.items()}
    all_packages={}
    for group in result.values():all_packages.update(group['packages'])
    required=sum(p['wheel']['size'] for p in all_packages.values())
    print('selected wheels',len(all_packages),'total bytes',required,flush=True)
    (OUT/'resolution.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    wheelhouse=SCRATCH/'wheelhouse';wheelhouse.mkdir(parents=True,exist_ok=True)
    for name,item in all_packages.items():
        wheel=item['wheel'];path=fetch(wheel['url'],'wheel',limit=40*1024*1024)
        assert path.stat().st_size==wheel['size'] and hashlib.sha256(path.read_bytes()).hexdigest()==wheel['digests']['sha256']
        dest=wheelhouse/wheel['filename'];shutil.copyfile(path,dest)
        print(name,item['version'],dest.stat().st_size,flush=True)
    for group,data in result.items():
        lines=[f'{p["name"]}=={p["version"]} --hash=sha256:{p["wheel"]["digests"]["sha256"]}' for p in data['packages'].values()]
        (OUT/f'{group}-requirements.lock').write_text('\n'.join(sorted(lines))+'\n',encoding='utf8')
    print('fixed wheel closures ready; no package installed into production',flush=True)

if __name__=='__main__':main()
