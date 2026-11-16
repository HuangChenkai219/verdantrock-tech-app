"""Public package/advisory acquisition only; credentials, providers and stores unused."""
from pathlib import Path
import hashlib,json,shutil,sys
from urllib.parse import urlsplit
import requests
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename,canonicalize_name
from packaging.requirements import Requirement

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'
TMP=ROOT/'.pytest-tmp/oss-01-2-r2'
HOSTS={'pypi.org','files.pythonhosted.org','security.apache.org','arrow.apache.org',
       'raw.githubusercontent.com','api.github.com','api.osv.dev','cyclonedx.org'}
SESSION=requests.Session();SESSION.trust_env=False

def save(name,obj):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def fetch(url,name,limit=16*1024*1024,body=None):
    assert urlsplit(url).scheme=='https' and urlsplit(url).hostname in HOSTS
    dest=TMP/'downloads'/name;dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():raise FileExistsError(dest)
    response=SESSION.post(url,json=body,timeout=(15,45),stream=True,allow_redirects=False) if body is not None else SESSION.get(url,timeout=(15,45),stream=True,allow_redirects=False)
    response.raise_for_status();assert not response.is_redirect
    count=0;h=hashlib.sha256()
    with dest.open('xb') as f:
        for data in response.iter_content(1024*128):
            count+=len(data)
            if count>limit:raise ValueError('Public download size bound')
            f.write(data);h.update(data)
    row={'url':url,'path':str(dest.relative_to(ROOT)),'bytes':count,'sha256':h.hexdigest(),'http_status':response.status_code,'authentication':'none; requests trust_env=False; no redirects'}
    with (OUT/'acquisition.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
    return dest

def meta(name,version=None):
    path=fetch('https://pypi.org/pypi/'+name+('/'+version if version else '')+'/json',f'{name}-{version or "latest"}.json')
    return json.loads(path.read_bytes())

def wheel(j):
    rank={tag:i for i,tag in enumerate(sys_tags())};choices=[]
    for item in j['urls']:
        if not item['filename'].endswith('.whl') or item.get('yanked'):continue
        matches=[rank[t] for t in parse_wheel_filename(item['filename'])[3] if t in rank]
        if matches:choices.append((min(matches),item))
    if not choices:raise ValueError('No supported stable Wheel: '+j['info']['name'])
    return min(choices,key=lambda x:x[0])[1]

def main():
    TMP.mkdir(exist_ok=True,parents=True)
    latest=meta('pyarrow');save('pyarrow-release-discovery.json',{'latest':latest['info']['version'],'requires_python':latest['info']['requires_python'],'vulnerabilities':latest.get('vulnerabilities',[])})
    # 26.0.1 is a stable maintenance release; verify exact availability, never float.
    fixed='26.0.1'  # Frozen R2 experiment; latest is discovery only, never a fallback.
    j=meta('pyarrow',fixed);w=wheel(j)
    assert j['info']['version']==fixed and not w.get('yanked')
    save('fixed-selection.json',{'version':fixed,'wheel':w,'requires_python':j['info']['requires_python'],'requires_dist':j['info'].get('requires_dist') or [],'license_expression':j['info'].get('license_expression'),'reason':'Fixed stable release, official vendor advisory >=26; production <24 unchanged'})
    path=fetch(w['url'],w['filename'],limit=70*1024*1024)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==w['digests']['sha256']
    house=TMP/'wheelhouse';house.mkdir(exist_ok=True)
    shutil.copyfile(path,house/w['filename'])
    old=json.loads((ROOT/'docs/oss/evidence/oss_01_2_r1/maintenance-resolution.json').read_text(encoding='utf-8'))
    for item in old['packages'].values():
        p=ROOT/'.pytest-tmp/oss-01-2-r1/wheelhouse'/item['wheel']['filename']
        assert hashlib.sha256(p.read_bytes()).hexdigest()==item['wheel']['digests']['sha256']
        shutil.copyfile(p,house/p.name)
    for label,ver in [('baseline','23.0.1'),('fixed',fixed)]:
        closure=json.loads(json.dumps(old))
        if label=='fixed':closure['packages']['pyarrow'].update(version=fixed,wheel=w,requires_dist=j['info'].get('requires_dist') or [],license_expression=j['info'].get('license_expression'),upload_time=w['upload_time_iso_8601'])
        save(label+'-resolution.json',closure)
        lines=sorted(f'{p["name"]}=={p["version"]} --hash=sha256:{p["wheel"]["digests"]["sha256"]}' for p in closure['packages'].values())
        (OUT/(label+'-requirements.lock')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    sources={
      'apache-security.html':'https://security.apache.org/projects/arrow/',
      'CVE-2026-92287.json':'https://raw.githubusercontent.com/CVEProject/cvelistV5/main/cves/2026/92xxx/CVE-2026-92287.json',
      'arrow-release.html':f'https://arrow.apache.org/release/{fixed}.html',
      'arrow-tag.json':f'https://api.github.com/repos/apache/arrow/git/ref/tags/apache-arrow-{fixed}',
      'thirdparty-versions.txt':f'https://raw.githubusercontent.com/apache/arrow/apache-arrow-{fixed}/cpp/thirdparty/versions.txt',
      'arrow-wheel-build.yml':f'https://raw.githubusercontent.com/apache/arrow/apache-arrow-{fixed}/dev/tasks/python-wheels/github.windows.yml',
      'bom-1.6.schema.json':'https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/bom-1.6.schema.json',
      'spdx.schema.json':'https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/spdx.schema.json',
      'jsf-0.82.schema.json':'https://raw.githubusercontent.com/CycloneDX/specification/1.6/schema/jsf-0.82.schema.json',
    }
    failures=[]
    for name,url in sources.items():
        try:p=fetch(url,name);shutil.copyfile(p,OUT/name)
        except Exception as e:failures.append({'url':url,'error':type(e).__name__+': '+str(e)[:240]})
    save('source-acquisition-errors.json',failures)
    # Tools isolated from both production and experiment runtime environments.
    tools={'packages':{},'edges':[]};pending=['pefile==2024.8.26','jsonschema==4.26.0']
    for raw in pending:
        req=Requirement(raw);info=meta(req.name,str(next(iter(req.specifier))).lstrip('='));item=wheel(info)
        tools['packages'][canonicalize_name(req.name)]={'name':info['info']['name'],'version':info['info']['version'],'wheel':item,'requires_dist':info['info'].get('requires_dist') or []}
    queue=list(tools['packages'])
    while queue:
        parent=queue.pop(0)
        for raw in tools['packages'][parent]['requires_dist']:
            req=Requirement(raw)
            if req.marker and not req.marker.evaluate({'extra':''}):continue
            name=canonicalize_name(req.name);tools['edges'].append({'from':parent,'to':name,'requirement':str(req)})
            if name in tools['packages']:
                assert tools['packages'][name]['version'] in req.specifier;continue
            info=meta(name);assert info['info']['version'] in req.specifier;item=wheel(info)
            tools['packages'][name]={'name':info['info']['name'],'version':info['info']['version'],'wheel':item,'requires_dist':info['info'].get('requires_dist') or []};queue.append(name)
    for item in tools['packages'].values():
        w=item['wheel'];p=fetch(w['url'],w['filename'],limit=25*1024*1024)
        assert hashlib.sha256(p.read_bytes()).hexdigest()==w['digests']['sha256'];shutil.copyfile(p,house/p.name)
    save('tools-resolution.json',tools)
    (OUT/'tools-requirements.lock').write_text('\n'.join(sorted(f'{p["name"]}=={p["version"]} --hash=sha256:{p["wheel"]["digests"]["sha256"]}' for p in tools['packages'].values()))+'\n',encoding='utf-8')
    print(json.dumps({'fixed':fixed,'runtime_packages':len(old['packages']),'tool_packages':len(tools['packages']),'source_failures':failures},indent=2))

if __name__=='__main__':main()
