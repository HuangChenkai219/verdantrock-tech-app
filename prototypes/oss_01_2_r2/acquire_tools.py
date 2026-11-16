"""Independent retry for audit tools; no overwrite of first acquisition evidence."""
from acquire import fetch,wheel,save,OUT,TMP
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
import json,shutil

def metadata(name,version=None):
    p=fetch('https://pypi.org/pypi/'+name+('/'+version if version else '')+'/json','tools-retry-'+name+'-'+(version or 'latest')+'.json')
    return json.loads(p.read_bytes())

def main():
    packages={};edges=[];queue=[('pefile','2024.8.26'),('jsonschema','4.26.0')]
    while queue:
        name,version=queue.pop(0);name=canonicalize_name(name)
        if name in packages:continue
        info=metadata(name,version);w=wheel(info)
        packages[name]={'name':info['info']['name'],'version':info['info']['version'],'wheel':w,'requires_dist':info['info'].get('requires_dist') or [],'license_expression':info['info'].get('license_expression')}
        for raw in packages[name]['requires_dist']:
            req=Requirement(raw)
            if req.marker and not req.marker.evaluate({'extra':''}):continue
            child=canonicalize_name(req.name);edges.append({'from':name,'to':child,'requirement':str(req)})
            queue.append((child,None))
    for edge in edges:assert packages[edge['to']]['version'] in Requirement(edge['requirement']).specifier
    for p in packages.values():
        w=p['wheel'];src=fetch(w['url'],'tools-retry-'+w['filename'],limit=25*1024*1024)
        import hashlib
        assert hashlib.sha256(src.read_bytes()).hexdigest()==w['digests']['sha256'];shutil.copyfile(src,TMP/'wheelhouse'/w['filename'])
    save('tools-resolution.json',{'packages':packages,'edges':edges})
    (OUT/'tools-requirements.lock').write_text('\n'.join(sorted(f'{p["name"]}=={p["version"]} --hash=sha256:{p["wheel"]["digests"]["sha256"]}' for p in packages.values()))+'\n',encoding='utf-8')
    print('Fixed tools:',len(packages))

if __name__=='__main__':main()
